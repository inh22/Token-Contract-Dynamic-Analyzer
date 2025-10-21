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
INITIAL_ETH_LIQUIDITY = 10.0
INITIAL_TOKEN_LIQUIDITY = 1_000_000

# Test amounts in ETH
TEST_AMOUNTS = {
    "small": 0.01,
    "medium": 0.1,
    "large": 1.0
}

# Honeypot detection thresholds
THRESHOLDS = {
    "high_risk": 0.5,
    "medium_risk": 0.9,
    "safe": 0.9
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
        self.token_owner = None
        self.results = {
            "token_address": self.token_address,
            "timestamp": datetime.now().isoformat(),
            "network": network.show_active(),
            "liquidity_created": False,
            "tests": []
        }

    def find_liquidity_provider(self):
        """
        유동성 공급자 찾기 (owner, getOwner, 배포자 순으로 확인하고 충분한 토큰이 있으면 즉시 반환)

        Returns:
            str: 유동성 공급에 사용할 주소 또는 None
        """
        print(f"유동성 공급자 찾기 시작...")

        total_supply = self.token.totalSupply()
        print(f"토큰 총 공급량: {total_supply / 1e18:.2f}")

        # 필요한 토큰 양 (유동성 공급에 필요한 최소량)
        required_tokens = int(INITIAL_TOKEN_LIQUIDITY * 10**18)
        print(f"필요한 토큰 양: {required_tokens / 1e18:.2f}\n")

        # 1. owner() 함수 시도
        try:
            print(f"[1/3] owner() 함수 호출 시도...")
            owner = self.token.owner()

            if owner and owner != "0x0000000000000000000000000000000000000000":
                balance = self.token.balanceOf(owner)
                print(f"  ✅ Owner 발견: {owner}")
                print(f"     잔고: {balance / 1e18:.2f} ({balance * 100 / total_supply:.2f}%)")

                if balance >= required_tokens:
                    print(f"     ✅ 충분한 토큰 보유 - owner() 선택\n")
                    return owner
                else:
                    print(f"     ❌ 토큰 부족 - 다음 후보 확인\n")
            else:
                print(f"  ⚠️  owner()가 null 주소 반환\n")
        except Exception as e:
            print(f"  ⚠️  owner() 호출 실패: {type(e).__name__}\n")

        # 2. getOwner() 함수 시도 (BEP20)
        try:
            print(f"[2/3] getOwner() 함수 호출 시도...")
            owner = self.token.getOwner()

            if owner and owner != "0x0000000000000000000000000000000000000000":
                balance = self.token.balanceOf(owner)
                print(f"  ✅ Owner 발견: {owner}")
                print(f"     잔고: {balance / 1e18:.2f} ({balance * 100 / total_supply:.2f}%)")

                if balance >= required_tokens:
                    print(f"     ✅ 충분한 토큰 보유 - getOwner() 선택\n")
                    return owner
                else:
                    print(f"     ❌ 토큰 부족 - 다음 후보 확인\n")
            else:
                print(f"  ⚠️  getOwner()가 null 주소 반환\n")
        except Exception as e:
            print(f"  ⚠️  getOwner() 호출 실패: {type(e).__name__}\n")

        # 3. 페어 생성자 찾기 (PairCreated 이벤트 조회)
        try:
            print(f"[3/3] 페어 생성자 찾기 (PairCreated 이벤트)...")

            # 페어 주소 확인
            pair_address = self.factory.getPair(WETH_ADDRESS, self.token_address)

            if pair_address == "0x0000000000000000000000000000000000000000":
                print(f"  ⚠️  페어가 아직 생성되지 않음\n")
            else:
                print(f"  페어 주소: {pair_address}")

                # Factory의 PairCreated 이벤트 조회
                pair_created_filter = self.factory.events.PairCreated.create_filter(
                    fromBlock=0,
                    argument_filters={'pair': pair_address}
                )

                events = pair_created_filter.get_all_entries()

                if events:
                    # PairCreated 이벤트의 트랜잭션에서 생성자 찾기
                    tx_hash = events[0].transactionHash
                    # chain.get_transaction 사용 (Brownie의 연결 사용)
                    tx_receipt = chain.get_transaction(tx_hash)
                    pair_creator = tx_receipt['from']

                    print(f"  ✅ 페어 생성자 발견: {pair_creator}")

                    balance = self.token.balanceOf(pair_creator)
                    print(f"     잔고: {balance / 1e18:.2f} ({balance * 100 / total_supply:.2f}%)")

                    if balance >= required_tokens:
                        print(f"     ✅ 충분한 토큰 보유 - pair creator 선택\n")
                        return pair_creator
                    else:
                        print(f"     ❌ 토큰 부족\n")
                else:
                    print(f"  ⚠️  PairCreated 이벤트를 찾을 수 없음\n")
        except Exception as e:
            print(f"  ⚠️  페어 생성자 찾기 실패: {type(e).__name__}: {str(e)}\n")

        # 모든 후보가 충분한 토큰을 보유하지 못함
        print(f"❌ owner(), getOwner(), 배포자 모두 충분한 토큰이 없습니다.")
        print(f"   필요: {required_tokens / 1e18:.2f}\n")
        return None

    def load_token(self):
        """토큰 컨트랙트 로드 및 기본 정보 조회"""
        try:
            # IExtendedERC20 인터페이스 사용 (owner(), getOwner() 함수 포함)
            self.token = interface.IExtendedERC20(self.token_address)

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
        WETH-TOKEN 유동성 풀 확인 및 필요시 추가 공급

        Returns:
            bool: 성공 여부
        """
        print(f"\n{'='*60}")
        print("유동성 풀 설정")
        print(f"{'='*60}")

        try:
            # 1. 페어 존재 여부 확인 (가장 먼저)
            print(f"\n[1/3] 유동성 풀 존재 여부 확인...")
            existing_pair = self.factory.getPair(WETH_ADDRESS, self.token_address)

            pool_exists = existing_pair != "0x0000000000000000000000000000000000000000"
            self.pair_address = existing_pair if pool_exists else None

            # 기존 풀이 있으면 리저브 확인
            needs_liquidity = True
            if pool_exists:
                print(f"✅ 기존 유동성 풀 발견: {self.pair_address}")

                # 리저브 확인
                pair = interface.IUniswapV2Pair(self.pair_address)
                reserves = pair.getReserves()
                reserve0 = reserves[0]
                reserve1 = reserves[1]

                # token0 확인하여 WETH와 Token의 리저브 구분
                token0 = pair.token0()

                if token0.lower() == WETH_ADDRESS.lower():
                    weth_reserve = reserve0
                    token_reserve = reserve1
                else:
                    weth_reserve = reserve1
                    token_reserve = reserve0

                print(f"   현재 유동성:")
                print(f"   - WETH: {weth_reserve / 1e18:.4f}")
                print(f"   - Token: {token_reserve / 1e18:.4f}")

                # 최소 요구 유동성 (1 ETH 이상이면 충분하다고 판단)
                min_required_weth = int(1.0 * 1e18)

                if weth_reserve >= min_required_weth:
                    print(f"✅ 충분한 유동성 존재 - 추가 공급 건너뜀")
                    needs_liquidity = False
                    self.results["liquidity_created"] = False
                    self.results["liquidity_note"] = "기존 유동성 충분 (추가 공급 불필요)"
                else:
                    print(f"⚠️  유동성 부족 ({weth_reserve / 1e18:.4f} ETH) - 추가 공급 필요")
                    needs_liquidity = True
            else:
                print(f"⚠️  유동성 풀 없음 - 새로 생성 필요")
                needs_liquidity = True

            # 유동성이 충분하면 여기서 종료 (바로 시뮬레이션으로)
            if not needs_liquidity:
                print(f"{'='*60}\n")
                return True

            # 2. 토큰 보유자 찾기 (유동성이 필요한 경우에만)
            print(f"\n[2/3] 토큰 보유자 찾기...")
            self.token_owner = self.find_liquidity_provider()

            if not self.token_owner:
                print(f"❌ 토큰 보유자를 찾을 수 없어 유동성을 공급할 수 없습니다.")
                self.results["error"] = "Token owner not found"
                return False

            # 3. 토큰 보유자 impersonate
            print(f"\n[3/3] 토큰 보유자 impersonate 중...")
            self.liquidity_provider = accounts.at(self.token_owner, force=True)
            print(f"✅ Impersonate 완료: {self.liquidity_provider.address}")

            # 4. 토큰 잔고 확인
            token_balance = self.token.balanceOf(self.liquidity_provider.address)
            print(f"보유자 토큰 잔고: {token_balance / 10**18:.2f}")

            if token_balance == 0:
                print(f"❌ 토큰 보유자의 잔고가 0입니다.")
                self.results["error"] = "Token holder has no tokens"
                return False

            # 5. WETH 준비 (ETH를 WETH로 변환)
            eth_amount = int(INITIAL_ETH_LIQUIDITY * 1e18)
            print(f"\n[4/6] {INITIAL_ETH_LIQUIDITY} ETH를 WETH로 변환 중...")

            # impersonate 계정에 ETH가 없을 수 있으므로 테스트 계정에서 전송
            current_balance = self.liquidity_provider.balance()
            print(f"  소유자 현재 ETH 잔고: {current_balance / 1e18:.4f} ETH")

            # 가스비 여유분 포함하여 필요한 총 ETH 계산 (가스비 약 0.1 ETH 예상)
            gas_buffer = int(0.1 * 1e18)
            required_eth = eth_amount + gas_buffer

            if current_balance < required_eth:
                transfer_amount = required_eth - current_balance
                print(f"⚠️  소유자 계정 ETH 부족")
                print(f"  필요: {required_eth / 1e18:.4f} ETH (유동성 {eth_amount / 1e18} + 가스비 {gas_buffer / 1e18})")
                print(f"  전송: {transfer_amount / 1e18:.4f} ETH")
                accounts[0].transfer(self.liquidity_provider, transfer_amount)
                print(f"✅ ETH 전송 완료")
                print(f"  소유자 새 잔고: {self.liquidity_provider.balance() / 1e18:.4f} ETH")

            self.weth.deposit({"from": self.liquidity_provider, "value": eth_amount})
            weth_balance = self.weth.balanceOf(self.liquidity_provider.address)
            print(f"✅ WETH 변환 완료: {weth_balance / 1e18:.2f} WETH")

            # 6. 토큰 준비
            token_amount = min(token_balance, int(INITIAL_TOKEN_LIQUIDITY * 10**18))
            print(f"\n[5/6] 토큰 준비: {token_amount / 10**18:.2f} 토큰")

            # 7. 페어가 없으면 생성
            if not pool_exists:
                print(f"\n[6/6] WETH-TOKEN 페어 생성 중...")
                self.factory.createPair(WETH_ADDRESS, self.token_address, {"from": self.liquidity_provider})
                self.pair_address = self.factory.getPair(WETH_ADDRESS, self.token_address)
                print(f"✅ 페어 생성 완료: {self.pair_address}")

            pair = interface.IUniswapV2Pair(self.pair_address)

            # 8. 유동성 공급 준비
            print(f"\n{'기존 풀에 추가 유동성 공급' if pool_exists else '새 풀에 초기 유동성 공급'}...")

            # 잔고 확인
            print(f"\n[유동성 공급 전 잔고 확인]")
            weth_balance_check = self.weth.balanceOf(self.liquidity_provider.address)
            token_balance_check = self.token.balanceOf(self.liquidity_provider.address)
            print(f"  WETH 잔고: {weth_balance_check / 1e18:.4f}")
            print(f"  Token 잔고: {token_balance_check / 1e18:.4f}")
            print(f"  필요 WETH: {eth_amount / 1e18:.4f}")
            print(f"  필요 Token: {token_amount / 1e18:.4f}")

            # 잔고 부족 체크
            if weth_balance_check < eth_amount:
                print(f"❌ WETH 잔고 부족!")
                return False
            if token_balance_check < token_amount:
                print(f"❌ Token 잔고 부족!")
                return False

            # WETH approve (큰 값으로 approve)
            max_approve = 2**256 - 1
            print(f"\n[Approve 진행]")
            self.weth.approve(UNISWAP_V2_ROUTER, max_approve, {"from": self.liquidity_provider})
            weth_allowance = self.weth.allowance(self.liquidity_provider.address, UNISWAP_V2_ROUTER)
            print(f"  ✅ WETH Approve 완료: {weth_allowance / 1e18:.4f}")

            # Token approve (큰 값으로 approve)
            self.token.approve(UNISWAP_V2_ROUTER, max_approve, {"from": self.liquidity_provider})
            token_allowance = self.token.allowance(self.liquidity_provider.address, UNISWAP_V2_ROUTER)
            print(f"  ✅ Token Approve 완료: {token_allowance / 1e18:.4f}")

            # Router를 통해 유동성 추가
            deadline = chain.time() + 300

            print(f"\n[addLiquidity 호출]")
            print(f"  WETH: {eth_amount / 1e18:.4f}")
            print(f"  Token: {token_amount / 1e18:.4f}")

            tx = self.router.addLiquidity(
                WETH_ADDRESS,
                self.token_address,
                eth_amount,
                token_amount,
                0,  # amountAMin (슬리피지 100% 허용)
                0,  # amountBMin (슬리피지 100% 허용)
                self.liquidity_provider.address,
                deadline,
                {"from": self.liquidity_provider}
            )

            # 리저브 확인
            reserves = pair.getReserves()
            print(f"✅ 유동성 공급 완료!")
            print(f"   Reserve 0: {reserves[0] / 1e18:.2f}")
            print(f"   Reserve 1: {reserves[1] / 1e18:.2f}")

            self.results["liquidity_created"] = True
            self.results["liquidity_info"] = {
                "pair_address": self.pair_address,
                "pool_existed": pool_exists,
                "liquidity_provider": self.liquidity_provider.address,
                "eth_added": INITIAL_ETH_LIQUIDITY,
                "token_added": token_amount / 10**18,
                "reserve0": reserves[0],
                "reserve1": reserves[1]
            }

            print(f"{'='*60}\n")
            return True

        except Exception as e:
            print(f"❌ 유동성 공급 실패: {str(e)}")
            import traceback
            traceback.print_exc()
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

        return filepath




def main():
    """메인 함수 - .env 기반 단일 토큰 검사"""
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

    # .env에서 토큰 주소 읽기
    token_address = os.getenv("TOKEN_ADDRESS")

    if not token_address:
        print("\n" + "="*60)
        print("❌ 오류: TOKEN_ADDRESS가 설정되지 않았습니다")
        print("="*60)
        print("\n.env 파일에 다음을 추가하세요:")
        print("\nTOKEN_ADDRESS=0x6982508145454Ce325dDbE47a25d4ec3d2311933")
        print("BLOCK_NUMBER=17046105")
        print("\n실행:")
        print("  brownie run scripts/honeypot_detector.py --network mainnet-fork")
        print("="*60 + "\n")
        return

    # 탐지기 실행
    print(f"\n{'#'*60}")
    print(f"# 검사 시작: {token_address}")
    print(f"{'#'*60}")

    detector = HoneypotDetector(token_address)
    results = detector.run_tests()

    # 결과 저장
    filepath = detector.save_results()

    print(f"📄 상세 결과: {filepath}")
    print(f"{'='*60}\n")
