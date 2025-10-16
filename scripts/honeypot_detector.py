#!/usr/bin/python3
"""
Brownie 동적 허니팟 탐지기
토큰 주소를 입력받아 메인넷 포크 환경에서 매수/매도 시뮬레이션을 수행하고
허니팟 여부를 판단합니다.
"""

import json
import os
from datetime import datetime
from pathlib import Path

from brownie import accounts, chain, interface, network
from brownie.network import gas_price
from eth_utils import to_checksum_address


# Constants
UNISWAP_V2_ROUTER = "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D"
UNISWAP_V2_FACTORY = "0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f"
WETH_ADDRESS = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"

# Liquidity pool settings
INITIAL_ETH_LIQUIDITY = 10.0  # 초기 유동성 풀에 추가할 ETH 양
INITIAL_TOKEN_LIQUIDITY = 1_000_000  # 초기 유동성 풀에 추가할 토큰 양

# Test amounts in ETH
TEST_AMOUNTS = {
    "small": 0.01,      # 소액
    "medium": 0.1,      # 중간량
    "large": 1.0        # 대량
}

# Honeypot detection thresholds
THRESHOLDS = {
    "high_risk": 0.5,    # 50% 미만 회수시 강한 의심
    "medium_risk": 0.9,  # 90% 미만 회수시 주의
    "safe": 0.9          # 90% 이상 회수시 정상
}


class HoneypotDetector:
    """허니팟 탐지 클래스"""

    def __init__(self, token_address):
        """
        초기화

        Args:
            token_address (str): 검사할 토큰 주소
        """
        self.token_address = to_checksum_address(token_address)
        self.router = interface.IUniswapV2Router02(UNISWAP_V2_ROUTER)
        self.factory = interface.IUniswapV2Factory(UNISWAP_V2_FACTORY)
        self.weth = interface.IWETH(WETH_ADDRESS)
        self.pair_address = None
        self.liquidity_provider = None
        self.results = {
            "token_address": self.token_address,
            "timestamp": datetime.now().isoformat(),
            "network": network.show_active(),
            "liquidity_created": False,
            "tests": []
        }

    def load_token(self):
        """토큰 컨트랙트 로드 및 기본 정보 조회"""
        try:
            self.token = interface.IERC20(self.token_address)

            # 토큰 기본 정보 조회
            try:
                name = self.token.name()
            except:
                name = "Unknown"

            try:
                symbol = self.token.symbol()
            except:
                symbol = "Unknown"

            try:
                decimals = self.token.decimals()
            except:
                decimals = 18

            self.results["token_info"] = {
                "name": name,
                "symbol": symbol,
                "decimals": decimals
            }

            print(f"\n{'='*60}")
            print(f"토큰 정보")
            print(f"{'='*60}")
            print(f"주소: {self.token_address}")
            print(f"이름: {name}")
            print(f"심볼: {symbol}")
            print(f"소수점: {decimals}")
            print(f"{'='*60}\n")

            return True

        except Exception as e:
            print(f"❌ 토큰 로드 실패: {str(e)}")
            self.results["error"] = f"Token load failed: {str(e)}"
            return False

    def create_liquidity_pool(self):
        """
        WETH-TOKEN 유동성 풀 생성

        Returns:
            bool: 성공 여부
        """
        print(f"\n{'='*60}")
        print("유동성 풀 생성")
        print(f"{'='*60}")

        try:
            # 유동성 공급자 계정 (accounts[9] 사용 - 테스트 계정과 분리)
            self.liquidity_provider = accounts[9]

            # 1. 페어 존재 여부 확인
            existing_pair = self.factory.getPair(WETH_ADDRESS, self.token_address)

            if existing_pair != "0x0000000000000000000000000000000000000000":
                print(f"⚠️  기존 유동성 풀 발견: {existing_pair}")
                print("기존 풀을 사용하는 대신 새로운 풀을 생성합니다...")
                # 실제로는 기존 풀이 있어도 우리가 만든 게 아니므로 새로 만들어야 함
                # 하지만 Uniswap V2는 페어가 이미 있으면 생성 불가
                self.pair_address = existing_pair
                self.results["liquidity_created"] = False
                self.results["liquidity_note"] = "기존 유동성 풀 사용"
                print(f"✅ 기존 유동성 풀 사용: {self.pair_address}\n")
                return True

            # 2. 토큰 밸런스 확인
            token_balance = self.token.balanceOf(self.liquidity_provider.address)
            print(f"LP 계정 토큰 잔고: {token_balance / 10**18:.2f}")

            if token_balance == 0:
                print(f"❌ LP 계정에 토큰이 없습니다. 토큰 총 공급량을 확인하세요.")
                self.results["error"] = "Liquidity provider has no tokens"
                return False

            # 3. WETH 준비 (ETH를 WETH로 변환)
            eth_amount = int(INITIAL_ETH_LIQUIDITY * 1e18)
            print(f"\n[1/5] {INITIAL_ETH_LIQUIDITY} ETH를 WETH로 변환 중...")

            self.weth.deposit({"from": self.liquidity_provider, "value": eth_amount})
            weth_balance = self.weth.balanceOf(self.liquidity_provider.address)
            print(f"✅ WETH 변환 완료: {weth_balance / 1e18:.2f} WETH")

            # 4. 토큰 준비
            token_amount = min(token_balance, int(INITIAL_TOKEN_LIQUIDITY * 10**18))
            print(f"\n[2/5] 토큰 준비: {token_amount / 10**18:.2f} 토큰")

            # 5. 페어 생성
            print(f"\n[3/5] WETH-TOKEN 페어 생성 중...")
            tx = self.factory.createPair(WETH_ADDRESS, self.token_address, {"from": self.liquidity_provider})
            self.pair_address = self.factory.getPair(WETH_ADDRESS, self.token_address)
            print(f"✅ 페어 생성 완료: {self.pair_address}")

            pair = interface.IUniswapV2Pair(self.pair_address)

            # 6. 토큰 및 WETH를 페어에 전송
            print(f"\n[4/5] 유동성 토큰 전송 중...")

            # WETH 전송
            self.weth.transfer(self.pair_address, eth_amount, {"from": self.liquidity_provider})

            # 토큰 전송
            self.token.transfer(self.pair_address, token_amount, {"from": self.liquidity_provider})

            print(f"✅ WETH 전송: {eth_amount / 1e18:.2f}")
            print(f"✅ 토큰 전송: {token_amount / 10**18:.2f}")

            # 7. 유동성 민트
            print(f"\n[5/5] 유동성 민트 중...")
            tx = pair.mint(self.liquidity_provider.address, {"from": self.liquidity_provider})

            # 리저브 확인
            reserves = pair.getReserves()
            print(f"✅ 유동성 풀 생성 완료!")
            print(f"   Reserve 0: {reserves[0] / 1e18:.2f}")
            print(f"   Reserve 1: {reserves[1] / 1e18:.2f}")

            self.results["liquidity_created"] = True
            self.results["liquidity_info"] = {
                "pair_address": self.pair_address,
                "eth_added": INITIAL_ETH_LIQUIDITY,
                "token_added": token_amount / 10**18,
                "reserve0": reserves[0],
                "reserve1": reserves[1]
            }

            print(f"{'='*60}\n")
            return True

        except Exception as e:
            print(f"❌ 유동성 풀 생성 실패: {str(e)}")
            self.results["liquidity_error"] = str(e)
            return False

    def test_buy_sell(self, test_account, eth_amount, test_name):
        """
        매수/매도 테스트 수행

        Args:
            test_account: 테스트에 사용할 계정
            eth_amount (float): 테스트할 ETH 금액
            test_name (str): 테스트 이름

        Returns:
            dict: 테스트 결과
        """
        print(f"\n{'='*60}")
        print(f"{test_name} 테스트 ({eth_amount} ETH)")
        print(f"{'='*60}")

        test_result = {
            "test_name": test_name,
            "eth_amount": eth_amount,
            "account": str(test_account),
            "buy_success": False,
            "sell_success": False,
            "recovery_rate": 0,
            "messages": []
        }

        initial_eth_balance = test_account.balance()
        print(f"초기 ETH 잔고: {initial_eth_balance / 1e18:.4f} ETH")

        # 1. 매수 시도 (ETH -> TOKEN)
        try:
            print(f"\n[1/3] 매수 시도 중... ({eth_amount} ETH -> TOKEN)")

            deadline = chain.time() + 300  # 5분 후
            path = [WETH_ADDRESS, self.token_address]
            amount_in = int(eth_amount * 1e18)  # ETH를 Wei로 변환

            # 예상 토큰 수량 조회
            try:
                amounts_out = self.router.getAmountsOut(amount_in, path)
                expected_tokens = amounts_out[1]
                print(f"예상 토큰 수량: {expected_tokens / 1e18:.4f}")
            except Exception as e:
                print(f"⚠️  예상 수량 조회 실패: {str(e)}")
                expected_tokens = 0

            # 매수 실행
            tx = self.router.swapExactETHForTokensSupportingFeeOnTransferTokens(
                0,  # amountOutMin (슬리피지 100% 허용)
                path,
                test_account.address,
                deadline,
                {"from": test_account, "value": amount_in, "gas_price": "5 gwei"}
            )

            token_balance = self.token.balanceOf(test_account.address)
            test_result["buy_success"] = True
            test_result["tokens_received"] = token_balance
            print(f"✅ 매수 성공!")
            print(f"받은 토큰 수량: {token_balance / 1e18:.4f}")
            test_result["messages"].append(f"Buy successful: {token_balance / 1e18:.4f} tokens")

        except Exception as e:
            error_msg = str(e)
            print(f"❌ 매수 실패: {error_msg}")
            test_result["buy_error"] = error_msg
            test_result["messages"].append(f"Buy failed: {error_msg}")
            return test_result

        # 2. Approve 토큰 (TOKEN -> Router)
        try:
            print(f"\n[2/3] Router에 토큰 승인 중...")
            approve_tx = self.token.approve(
                UNISWAP_V2_ROUTER,
                token_balance,
                {"from": test_account, "gas_price": "5 gwei"}
            )
            print(f"✅ 승인 완료")
            test_result["messages"].append("Approve successful")

        except Exception as e:
            error_msg = str(e)
            print(f"❌ 승인 실패: {error_msg}")
            test_result["approve_error"] = error_msg
            test_result["messages"].append(f"Approve failed: {error_msg}")
            return test_result

        # 3. 매도 시도 (TOKEN -> ETH)
        try:
            print(f"\n[3/3] 매도 시도 중... (TOKEN -> ETH)")

            path = [self.token_address, WETH_ADDRESS]

            eth_balance_before_sell = test_account.balance()

            # 매도 실행
            tx = self.router.swapExactTokensForETHSupportingFeeOnTransferTokens(
                token_balance,
                0,  # amountOutMin (슬리피지 100% 허용)
                path,
                test_account.address,
                deadline,
                {"from": test_account, "gas_price": "5 gwei"}
            )

            eth_balance_after_sell = test_account.balance()
            eth_received = eth_balance_after_sell - eth_balance_before_sell

            test_result["sell_success"] = True
            test_result["eth_received"] = eth_received
            print(f"✅ 매도 성공!")
            print(f"받은 ETH: {eth_received / 1e18:.6f} ETH")
            test_result["messages"].append(f"Sell successful: {eth_received / 1e18:.6f} ETH")

            # 4. 실수령률 계산
            # 가스비 제외한 순수 거래 손실률 계산
            recovery_rate = (eth_received / amount_in) if amount_in > 0 else 0
            test_result["recovery_rate"] = recovery_rate

            print(f"\n{'='*60}")
            print(f"실수령률: {recovery_rate * 100:.2f}%")
            print(f"{'='*60}")

        except Exception as e:
            error_msg = str(e)
            print(f"❌ 매도 실패: {error_msg}")
            test_result["sell_error"] = error_msg
            test_result["messages"].append(f"Sell failed: {error_msg}")
            return test_result

        return test_result

    def run_tests(self):
        """모든 테스트 실행"""
        print(f"\n{'#'*60}")
        print(f"# 허니팟 탐지 테스트 시작")
        print(f"{'#'*60}")

        # 토큰 로드
        if not self.load_token():
            return self.results

        # 유동성 풀 생성
        if not self.create_liquidity_pool():
            print("❌ 유동성 풀 생성 실패로 테스트를 중단합니다.")
            return self.results

        # 각 금액별 테스트 수행
        for test_name, eth_amount in TEST_AMOUNTS.items():
            # 새로운 테스트 계정 생성 (충분한 ETH 보유)
            test_account = accounts[len(self.results["tests"])]

            # 메인넷 포크에서는 이미 ETH가 있음
            required_balance = int(eth_amount * 2 * 1e18)  # ETH를 Wei로 변환
            if test_account.balance() < required_balance:
                print(f"⚠️  계정 {test_account.address}의 ETH가 부족합니다.")
                continue

            # 테스트 실행
            test_result = self.test_buy_sell(test_account, eth_amount, test_name.upper())
            self.results["tests"].append(test_result)

        # 종합 판정
        self.analyze_results()

        return self.results

    def analyze_results(self):
        """테스트 결과 분석 및 허니팟 판정"""
        print(f"\n{'#'*60}")
        print(f"# 종합 분석 결과")
        print(f"{'#'*60}\n")

        # 매도 성공 여부 확인
        sell_success_count = sum(1 for test in self.results["tests"] if test["sell_success"])
        total_tests = len(self.results["tests"])

        if sell_success_count == 0:
            verdict = "HONEYPOT (강한 의심)"
            risk_level = "HIGH"
            reason = "모든 매도 시도가 실패했습니다."
            color = "🔴"
        else:
            # 실수령률 평균 계산
            recovery_rates = [test["recovery_rate"] for test in self.results["tests"] if test["sell_success"]]
            avg_recovery_rate = sum(recovery_rates) / len(recovery_rates) if recovery_rates else 0

            if avg_recovery_rate < THRESHOLDS["high_risk"]:
                verdict = "HONEYPOT (의심)"
                risk_level = "HIGH"
                reason = f"평균 실수령률이 {avg_recovery_rate * 100:.2f}%로 매우 낮습니다."
                color = "🔴"
            elif avg_recovery_rate < THRESHOLDS["medium_risk"]:
                verdict = "WARNING (주의)"
                risk_level = "MEDIUM"
                reason = f"평균 실수령률이 {avg_recovery_rate * 100:.2f}%로 낮습니다."
                color = "🟡"
            else:
                verdict = "SAFE (정상)"
                risk_level = "LOW"
                reason = f"평균 실수령률이 {avg_recovery_rate * 100:.2f}%로 정상 범위입니다."
                color = "🟢"

        self.results["verdict"] = {
            "conclusion": verdict,
            "risk_level": risk_level,
            "reason": reason,
            "sell_success_rate": f"{sell_success_count}/{total_tests}"
        }

        print(f"{color} 판정: {verdict}")
        print(f"📊 위험도: {risk_level}")
        print(f"💬 이유: {reason}")
        print(f"📈 매도 성공률: {sell_success_count}/{total_tests}")

        # 개별 테스트 결과 요약
        print(f"\n{'='*60}")
        print("개별 테스트 결과:")
        print(f"{'='*60}")
        for test in self.results["tests"]:
            print(f"\n[{test['test_name']}] {test['eth_amount']} ETH")
            print(f"  매수: {'✅ 성공' if test['buy_success'] else '❌ 실패'}")
            print(f"  매도: {'✅ 성공' if test['sell_success'] else '❌ 실패'}")
            if test['sell_success']:
                print(f"  실수령률: {test['recovery_rate'] * 100:.2f}%")

        print(f"\n{'#'*60}\n")

    def save_results(self):
        """결과를 JSON 파일로 저장"""
        # 파일명 생성: {token_address}-{timestamp}.json
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.token_address}-{timestamp}.json"

        # results 디렉토리 경로
        results_dir = Path(__file__).parent.parent / "results"
        results_dir.mkdir(exist_ok=True)

        filepath = results_dir / filename

        # JSON 저장
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.results, f, indent=2, ensure_ascii=False)

        print(f"💾 결과 저장: {filepath}")

        return filepath


def load_tokens_from_file(filepath="tokens.txt"):
    """
    파일에서 토큰 주소 목록을 읽어옴

    Args:
        filepath (str): 토큰 주소가 저장된 파일 경로

    Returns:
        list: 토큰 주소 목록
    """
    tokens = []

    # 프로젝트 루트에서 파일 찾기
    project_root = Path(__file__).parent.parent
    token_file = project_root / filepath

    if not token_file.exists():
        return tokens

    with open(token_file, 'r', encoding='utf-8') as f:
        for line in f:
            # 주석 제거 및 공백 제거
            line = line.split('#')[0].strip()

            # 빈 줄 건너뛰기
            if not line:
                continue

            # 0x로 시작하고 길이가 42인 주소만 추가
            if line.startswith("0x") and len(line) == 42:
                tokens.append(line)

    return tokens


def test_single_token(token_address):
    """
    단일 토큰 검사

    Args:
        token_address (str): 검사할 토큰 주소

    Returns:
        str: 결과 파일 경로
    """
    print(f"\n{'#'*60}")
    print(f"# 검사 시작: {token_address}")
    print(f"{'#'*60}")

    # 탐지기 실행
    detector = HoneypotDetector(token_address)
    results = detector.run_tests()

    # 결과 저장
    filepath = detector.save_results()

    return filepath


def main():
    """메인 함수 - 단일 토큰 또는 배치 검사"""
    import sys

    # 네트워크 확인
    if "fork" not in network.show_active():
        print("⚠️  경고: 메인넷 포크가 아닌 네트워크에서 실행 중입니다.")
        print("권장: --network mainnet-fork 옵션을 사용하세요.")

    print(f"\n{'='*60}")
    print(f"현재 네트워크: {network.show_active()}")
    print(f"블록 번호: {chain.height}")
    print(f"{'='*60}")

    # 가스 전략 설정 (저렴하게)
    gas_price("5 gwei")

    # 토큰 주소 결정 우선순위:
    # 1. 환경 변수 TOKEN_ADDRESS
    # 2. tokens.txt 파일의 목록

    token_address = os.getenv("TOKEN_ADDRESS")

    if token_address:
        # 단일 토큰 검사
        print(f"\n📍 단일 토큰 검사 모드")
        print(f"검사 토큰: {token_address}")

        filepath = test_single_token(token_address)

        print(f"\n✅ 탐지 완료!")
        print(f"📄 상세 결과: {filepath}")

    else:
        # tokens.txt에서 토큰 목록 읽기
        tokens = load_tokens_from_file("tokens.txt")

        if not tokens:
            print("\n" + "="*60)
            print("사용법:")
            print("="*60)
            print("\n방법 1: 단일 토큰 검사 (.env 파일)")
            print("  echo 'TOKEN_ADDRESS=0x6982508145454Ce325dDbE47a25d4ec3d2311933' >> .env")
            print("  brownie run scripts/honeypot_detector.py --network mainnet-fork")
            print("\n방법 2: 배치 검사 (tokens.txt 파일)")
            print("  1. tokens.txt 파일을 열어서 토큰 주소를 추가하세요")
            print("  2. brownie run scripts/honeypot_detector.py --network mainnet-fork")
            print("\n예시 tokens.txt:")
            print("  0x6982508145454Ce325dDbE47a25d4ec3d2311933  # PEPE")
            print("  0x95aD61b0a150d79219dCF64E1E6Cc01f0B64C4cE  # SHIB")
            print("="*60 + "\n")
            return

        # 배치 검사
        print(f"\n📍 배치 검사 모드")
        print(f"검사할 토큰 수: {len(tokens)}")
        print(f"{'='*60}")

        results_files = []
        successful = 0
        failed = 0

        for i, token in enumerate(tokens, 1):
            print(f"\n진행: {i}/{len(tokens)}")

            try:
                filepath = test_single_token(token)
                results_files.append(filepath)
                successful += 1
            except Exception as e:
                print(f"❌ 오류 발생: {str(e)}")
                failed += 1
                continue

        # 최종 요약
        print(f"\n{'='*60}")
        print(f"배치 검사 완료")
        print(f"{'='*60}")
        print(f"✅ 성공: {successful}")
        print(f"❌ 실패: {failed}")
        print(f"📁 결과 파일: {len(results_files)}개")
        print(f"\n결과 위치: results/")
        print(f"{'='*60}\n")
