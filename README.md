# Brownie 동적 허니팟 탐지기

Brownie를 활용하여 이더리움 메인넷 포크 환경에서 토큰의 허니팟 여부를 동적으로 탐지하는 도구입니다.

## 주요 기능

- ✅ **독립적인 유동성 풀 생성**: 기존 유동성에 의존하지 않고 자체 WETH-TOKEN 풀 생성
- ✅ **동적 테스트**: 실제 매수/매도 시뮬레이션을 통한 허니팟 탐지
- ✅ **3단계 금액 테스트**: 소액(0.01 ETH), 중간(0.1 ETH), 대량(1.0 ETH)
- ✅ **배치 검사**: tokens.txt 파일로 여러 토큰 한 번에 검사
- ✅ **자동 판정**: 위험도 레벨(HIGH/MEDIUM/LOW) 자동 분류
- ✅ **결과 저장**: JSON 형식으로 상세 결과 저장

## 작동 방식

1. **유동성 풀 생성**: 메인넷 포크에서 독립적인 WETH-TOKEN Uniswap V2 페어 생성
2. **초기 유동성 공급**: 10 ETH + 1,000,000 토큰을 페어에 공급
3. **매수/매도 테스트**: 3가지 금액으로 실제 스왑 트랜잭션 시뮬레이션
4. **실수령률 분석**: 투자 대비 회수율 계산하여 허니팟 판정

이 방식의 장점:
- 러그풀된 기존 유동성 풀 영향 없음
- WETH가 아닌 다른 페어 문제 해결
- 토큰의 순수한 전송 로직만 테스트

## 빠른 시작

### 1. 설치

```bash
# 의존성 설치
pip install -r requirements.txt

# .env 파일 생성
cp .env.example .env
```

### 2. RPC 설정

`.env` 파일을 편집하여 메인넷 RPC URL을 설정하세요:

```bash
# Infura 사용
WEB3_INFURA_PROJECT_ID=your_infura_project_id

# 또는 Alchemy/다른 RPC 사용
WEB3_PROVIDER_URI=https://eth-mainnet.g.alchemy.com/v2/your_api_key
```

**무료 RPC 제공**: [Infura](https://infura.io/), [Alchemy](https://www.alchemy.com/), [QuickNode](https://www.quicknode.com/)

### 3. 실행

#### 방법 A: 단일 토큰 검사

```bash
# .env에 토큰 주소 추가
echo 'TOKEN_ADDRESS=0x6982508145454Ce325dDbE47a25d4ec3d2311933' >> .env

# 실행
brownie run scripts/honeypot_detector.py --network mainnet-fork
```

#### 방법 B: 배치 검사 (추천)

```bash
# 1. tokens.txt 파일에 토큰 주소 추가
echo '0x6982508145454Ce325dDbE47a25d4ec3d2311933  # PEPE' >> tokens.txt
echo '0x95aD61b0a150d79219dCF64E1E6Cc01f0B64C4cE  # SHIB' >> tokens.txt

# 2. 실행
brownie run scripts/honeypot_detector.py --network mainnet-fork
```

## 판정 기준

| 판정 | 위험도 | 조건 |
|------|--------|------|
| 🔴 HONEYPOT (강한 의심) | HIGH | 매도 불가 또는 실수령률 < 50% |
| 🟡 WARNING (주의) | MEDIUM | 실수령률 50-90% |
| 🟢 SAFE (정상) | LOW | 실수령률 > 90% |

## 프로젝트 구조

```
token/
├── scripts/
│   └── honeypot_detector.py    # 메인 탐지 스크립트
├── interfaces/
│   ├── IERC20.json              # ERC-20 ABI
│   └── IUniswapV2Router02.json  # Uniswap V2 Router ABI
├── results/                     # JSON 결과 저장 디렉토리
├── tokens.txt                   # 검사할 토큰 목록
├── .env                         # 환경 변수 (RPC URL)
├── brownie-config.yaml          # Brownie 설정
├── requirements.txt             # Python 의존성
├── HONEYPOT_DETECTOR.md         # 상세 사용 설명서
└── EXAMPLES.md                  # 테스트 예시
```

## 결과 예시

```
============================================================
토큰 정보
============================================================
주소: 0x6982508145454Ce325dDbE47a25d4ec3d2311933
이름: Pepe
심볼: PEPE
소수점: 18
============================================================

[SMALL] 0.01 ETH
  매수: ✅ 성공
  매도: ✅ 성공
  실수령률: 97.50%

🟢 판정: SAFE (정상)
📊 위험도: LOW
💬 이유: 평균 실수령률이 97.50%로 정상 범위입니다.
```

결과는 `results/{토큰주소}-{타임스탬프}.json` 형식으로 저장됩니다.

## 탐지 가능한 허니팟 유형

1. **매도 차단형** - transfer/transferFrom에서 revert 발생
2. **높은 세금형** - 90% 이상의 과도한 수수료 부과
3. **화이트리스트형** - 특정 주소만 매도 가능
4. **타이밍 제한형** - 매수 후 일정 시간 동안 매도 불가

## 문서

- **[HONEYPOT_DETECTOR.md](HONEYPOT_DETECTOR.md)** - 상세 사용 설명서
- **[EXAMPLES.md](EXAMPLES.md)** - 테스트 예시 및 워크플로우

## 주의사항

- 이 도구는 **방어적 보안 목적**으로만 사용해야 합니다
- 메인넷 포크 환경에서 실행되므로 실제 가스비는 발생하지 않습니다
- 이 도구는 참고용이며, **투자 결정의 유일한 기준으로 사용하지 마세요**
- 무료 RPC는 요청 제한이 있을 수 있습니다

## 라이센스

MIT License

---

**면책 조항**: 이 도구는 교육 및 연구 목적으로만 제공됩니다. 실제 투자 결정을 내리기 전에 여러 도구로 교차 검증하고, 전문가의 조언을 구하세요. 투자에는 항상 위험이 따릅니다.
