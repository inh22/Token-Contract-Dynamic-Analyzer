# 동적 허니팟 탐지기 (Dynamic Honeypot Detector)

Brownie를 활용하여 이더리움 메인넷 포크 환경에서 토큰의 허니팟 여부를 동적으로 탐지하는 도구입니다.

## 기능

- **동적 테스트**: 실제 매수/매도 시뮬레이션을 통한 허니팟 탐지
- **3단계 금액 테스트**: 소액(0.01 ETH), 중간(0.1 ETH), 대량(1 ETH)
- **실수령률 계산**: 매도 시 실제 회수되는 ETH 비율 측정
- **자동 판정**: 위험도 레벨(HIGH/MEDIUM/LOW) 자동 분류
- **결과 저장**: JSON 형식으로 상세 결과 저장

## 설치

1. **의존성 설치**
```bash
pip install -r requirements.txt
```

2. **환경 변수 설정**

`.env` 파일을 생성하고 메인넷 RPC URL을 설정합니다:

```bash
cp .env.example .env
```

`.env` 파일 편집:
```
WEB3_INFURA_PROJECT_ID=your_infura_project_id_here
```

또는 직접 RPC URL 사용:
```
WEB3_PROVIDER_URI=https://eth-mainnet.g.alchemy.com/v2/your_api_key
```

**무료 RPC 제공 업체:**
- [Infura](https://infura.io/)
- [Alchemy](https://www.alchemy.com/)
- [QuickNode](https://www.quicknode.com/)

## 사용법

### 방법 1: 단일 토큰 검사 (.env 파일 사용)

`.env` 파일에 `TOKEN_ADDRESS`를 설정하면 해당 토큰 하나만 검사합니다.

```bash
# .env 파일에 추가
echo 'TOKEN_ADDRESS=0x6982508145454Ce325dDbE47a25d4ec3d2311933' >> .env

# 실행
brownie run scripts/honeypot_detector.py --network mainnet-fork
```

### 방법 2: 배치 검사 (tokens.txt 파일 사용) - 추천

여러 토큰을 한 번에 검사하려면 `tokens.txt` 파일을 사용합니다.

1. **tokens.txt 파일 편집**:

```bash
# tokens.txt 파일 예시
0x6982508145454Ce325dDbE47a25d4ec3d2311933  # PEPE
0x95aD61b0a150d79219dCF64E1E6Cc01f0B64C4cE  # SHIB
0x1f9840a85d5aF5bf1D1762F925BDADdC4201F984  # UNI
```

2. **실행**:

```bash
brownie run scripts/honeypot_detector.py --network mainnet-fork
```

스크립트가 `tokens.txt`에 있는 모든 토큰을 순차적으로 검사하고 각각의 결과를 저장합니다.

## 결과 해석

### 판정 기준

| 판정 | 위험도 | 조건 | 설명 |
|------|--------|------|------|
| 🔴 HONEYPOT (강한 의심) | HIGH | 매도 불가 | 모든 매도 시도가 실패 |
| 🔴 HONEYPOT (의심) | HIGH | 실수령률 < 50% | 매도 시 절반 이상 손실 |
| 🟡 WARNING (주의) | MEDIUM | 실수령률 50-90% | 높은 수수료/세금 |
| 🟢 SAFE (정상) | LOW | 실수령률 > 90% | 정상 범위의 거래 |

### 출력 예시

```
============================================================
토큰 정보
============================================================
주소: 0x1234...
이름: Example Token
심볼: EXT
소수점: 18
============================================================

============================================================
SMALL 테스트 (0.01 ETH)
============================================================
초기 ETH 잔고: 100.0000 ETH

[1/3] 매수 시도 중... (0.01 ETH -> TOKEN)
예상 토큰 수량: 1000.0000
✅ 매수 성공!
받은 토큰 수량: 1000.0000

[2/3] Router에 토큰 승인 중...
✅ 승인 완료

[3/3] 매도 시도 중... (TOKEN -> ETH)
✅ 매도 성공!
받은 ETH: 0.009500 ETH

============================================================
실수령률: 95.00%
============================================================

############################################################
# 종합 분석 결과
############################################################

🟢 판정: SAFE (정상)
📊 위험도: LOW
💬 이유: 평균 실수령률이 95.00%로 정상 범위입니다.
📈 매도 성공률: 3/3

============================================================
개별 테스트 결과:
============================================================

[SMALL] 0.01 ETH
  매수: ✅ 성공
  매도: ✅ 성공
  실수령률: 95.00%

[MEDIUM] 0.1 ETH
  매수: ✅ 성공
  매도: ✅ 성공
  실수령률: 94.50%

[LARGE] 1.0 ETH
  매수: ✅ 성공
  매도: ✅ 성공
  실수령률: 94.00%

############################################################

💾 결과 저장: d:\COINT\token\results\0x1234...-20250116_120000.json
```

## 결과 파일

테스트 결과는 `results/` 디렉토리에 JSON 형식으로 저장됩니다.

**파일명 형식**: `{토큰주소}-{타임스탬프}.json`

**JSON 구조**:
```json
{
  "token_address": "0x1234...",
  "timestamp": "2025-01-16T12:00:00",
  "network": "mainnet-fork",
  "token_info": {
    "name": "Example Token",
    "symbol": "EXT",
    "decimals": 18
  },
  "tests": [
    {
      "test_name": "SMALL",
      "eth_amount": 0.01,
      "buy_success": true,
      "sell_success": true,
      "recovery_rate": 0.95,
      "messages": [...]
    }
  ],
  "verdict": {
    "conclusion": "SAFE (정상)",
    "risk_level": "LOW",
    "reason": "평균 실수령률이 95.00%로 정상 범위입니다.",
    "sell_success_rate": "3/3"
  }
}
```

## 작동 원리

1. **메인넷 포크**: Ganache를 통해 이더리움 메인넷을 로컬에 포크
2. **토큰 정보 조회**: ERC-20 표준 함수로 토큰 정보 확인
3. **매수 테스트**: Uniswap V2 Router를 통해 ETH → TOKEN 스왑
4. **승인**: Router가 토큰을 사용할 수 있도록 approve
5. **매도 테스트**: TOKEN → ETH 스왑 시도
6. **실수령률 계산**: (받은 ETH / 투자한 ETH) × 100
7. **판정**: 실수령률과 성공 여부로 허니팟 판단

## 주의사항

- **메인넷 포크 필수**: 실제 유동성 풀 데이터를 사용하기 위해 메인넷 포크 환경 필요
- **RPC 제한**: 무료 RPC는 요청 제한이 있을 수 있음
- **가스비**: 실제 가스비는 발생하지 않음 (포크 환경)
- **유동성**: 유동성이 없는 토큰은 테스트가 실패할 수 있음
- **참고 자료**: 이 도구는 참고용이며, 투자 결정의 유일한 기준으로 사용하지 마세요

## 허니팟 탐지 기법

이 도구는 다음과 같은 허니팟 기법을 탐지할 수 있습니다:

### 1. 매도 차단
- **기법**: `transfer()` 또는 `transferFrom()` 함수에서 특정 조건 시 revert
- **탐지**: 매도 트랜잭션이 실패하면 탐지

### 2. 높은 세금/수수료
- **기법**: 매도 시 과도한 수수료 부과 (예: 90%)
- **탐지**: 실수령률이 비정상적으로 낮으면 탐지

### 3. 화이트리스트 방식
- **기법**: 특정 주소만 매도 가능
- **탐지**: 일반 계정으로 매도 시도 시 실패

### 4. 타이밍 제한
- **기법**: 매수 후 일정 시간 동안 매도 불가
- **탐지**: 즉시 매도 시도 시 실패

## 개발자 정보

- **스크립트**: [scripts/honeypot_detector.py](scripts/honeypot_detector.py)
- **인터페이스**:
  - [interfaces/IERC20.json](interfaces/IERC20.json)
  - [interfaces/IUniswapV2Router02.json](interfaces/IUniswapV2Router02.json)
- **설정**: [brownie-config.yaml](brownie-config.yaml)

## 문제 해결

### 1. "Network 'mainnet-fork' not found"
```bash
# brownie-config.yaml 파일을 확인하세요
# networks 섹션에 mainnet-fork가 정의되어 있어야 합니다
```

### 2. "HTTPError: 429 Too Many Requests"
```bash
# RPC 요청 제한 초과
# .env 파일에서 다른 RPC 제공자로 변경하세요
```

### 3. "Insufficient ETH balance"
```bash
# 메인넷 포크 환경에서는 자동으로 ETH가 할당됩니다
# --network mainnet-fork 옵션을 확인하세요
```

### 4. "Token has no liquidity"
```bash
# 토큰에 유동성이 없거나 Uniswap V2에 등록되지 않았습니다
# 다른 DEX를 지원하도록 스크립트를 수정할 수 있습니다
```

## 라이센스

이 프로젝트는 방어적 보안 목적으로만 사용되어야 합니다.

## 참고 자료

- [Brownie Documentation](https://eth-brownie.readthedocs.io/)
- [Uniswap V2 Documentation](https://docs.uniswap.org/contracts/v2/overview)
- [ERC-20 Token Standard](https://eips.ethereum.org/EIPS/eip-20)
