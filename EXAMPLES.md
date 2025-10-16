# 테스트 예시 토큰

허니팟 탐지기를 테스트해볼 수 있는 유명한 토큰 주소 목록입니다.

## 정상 토큰 (테스트용)

이더리움 메인넷의 유명하고 신뢰할 수 있는 토큰들:

### 1. Shiba Inu (SHIB)
```bash
brownie run scripts/honeypot_detector.py main 0x95aD61b0a150d79219dCF64E1E6Cc01f0B64C4cE --network mainnet-fork
```
- 주소: `0x95aD61b0a150d79219dCF64E1E6Cc01f0B64C4cE`
- 예상 결과: 🟢 SAFE

### 2. Pepe (PEPE)
```bash
brownie run scripts/honeypot_detector.py main 0x6982508145454Ce325dDbE47a25d4ec3d2311933 --network mainnet-fork
```
- 주소: `0x6982508145454Ce325dDbE47a25d4ec3d2311933`
- 예상 결과: 🟢 SAFE

### 3. Uniswap (UNI)
```bash
brownie run scripts/honeypot_detector.py main 0x1f9840a85d5aF5bf1D1762F925BDADdC4201F984 --network mainnet-fork
```
- 주소: `0x1f9840a85d5aF5bf1D1762F925BDADdC4201F984`
- 예상 결과: 🟢 SAFE

### 4. ChainLink (LINK)
```bash
brownie run scripts/honeypot_detector.py main 0x514910771AF9Ca656af840dff83E8264EcF986CA --network mainnet-fork
```
- 주소: `0x514910771AF9Ca656af840dff83E8264EcF986CA`
- 예상 결과: 🟢 SAFE

### 5. Wrapped Bitcoin (WBTC)
```bash
brownie run scripts/honeypot_detector.py main 0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599 --network mainnet-fork
```
- 주소: `0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599`
- 예상 결과: 🟢 SAFE

## 세금이 있는 토큰 (주의 필요)

일부 합법적인 토큰들도 거래 시 세금/수수료를 부과합니다:

### SafeMoon 유형 토큰들
이러한 토큰들은 매수/매도 시 10% 이상의 세금을 부과할 수 있습니다.
- 예상 결과: 🟡 WARNING (주의) 또는 🔴 HONEYPOT (의심)
- 이것이 반드시 사기는 아니지만, 높은 수수료에 주의해야 합니다

## 사용 시 주의사항

### ⚠️ 중요
1. **알려지지 않은 토큰**: 새로운 토큰이나 알려지지 않은 토큰을 테스트할 때는 특히 주의하세요
2. **유동성**: 유동성이 매우 낮은 토큰은 테스트가 실패할 수 있습니다
3. **DEX 지원**: 이 도구는 Uniswap V2만 지원합니다. Uniswap V3, Sushiswap 등은 지원하지 않습니다
4. **결과 해석**: 이 도구는 참고용이며, 투자 결정의 유일한 기준이 되어서는 안 됩니다

## 테스트 워크플로우

### 1. 환경 설정 확인
```bash
# .env 파일이 올바르게 설정되었는지 확인
cat .env

# 의존성 설치
pip install -r requirements.txt
```

### 2. 간단한 테스트 (UNI 토큰)
```bash
brownie run scripts/honeypot_detector.py main 0x1f9840a85d5aF5bf1D1762F925BDADdC4201F984 --network mainnet-fork
```

### 3. 결과 확인
```bash
# 콘솔 출력에서 판정 확인
# results/ 디렉토리에서 JSON 파일 확인
ls results/
```

### 4. JSON 결과 분석
```bash
# 가장 최근 결과 확인 (Windows PowerShell)
Get-Content (Get-ChildItem results/*.json | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName | ConvertFrom-Json

# Linux/Mac
cat $(ls -t results/*.json | head -1) | python -m json.tool
```

## 일반적인 허니팟 패턴

### 1. 매도 불가 (Cannot Sell)
```
❌ 매도 실패: execution reverted
판정: 🔴 HONEYPOT (강한 의심)
```

### 2. 높은 세금 (High Tax)
```
✅ 매도 성공
실수령률: 15.00%
판정: 🔴 HONEYPOT (의심)
```

### 3. 화이트리스트 (Whitelist Only)
```
✅ 매수 성공
❌ 매도 실패: not whitelisted
판정: 🔴 HONEYPOT (강한 의심)
```

### 4. 정상 토큰 (Normal Token)
```
✅ 매수 성공
✅ 매도 성공
실수령률: 97.50%
판정: 🟢 SAFE (정상)
```

## 문제 해결 예시

### 문제: "No liquidity"
```bash
# 해결: 토큰이 Uniswap V2에 유동성이 없을 수 있습니다
# Uniswap V3, Sushiswap 등 다른 DEX를 확인하세요
```

### 문제: "Transaction reverted"
```bash
# 해결: 이것이 허니팟의 징후일 수 있습니다
# 결과 JSON 파일에서 상세 에러 메시지를 확인하세요
```

### 문제: "RPC timeout"
```bash
# 해결: .env 파일에서 다른 RPC 제공자를 사용하세요
# 또는 유료 RPC 서비스를 고려하세요
```

## 추가 리소스

- [Honeypot.is](https://honeypot.is/) - 온라인 허니팟 검사 도구
- [Token Sniffer](https://tokensniffer.com/) - 토큰 보안 분석
- [DEXTools](https://www.dextools.io/) - DEX 분석 도구
- [Etherscan](https://etherscan.io/) - 이더리움 블록 탐색기

## 면책 조항

이 도구는 교육 및 연구 목적으로만 제공됩니다. 실제 투자 결정을 내리기 전에:
1. 여러 도구로 교차 검증하세요
2. 프로젝트의 소스 코드를 감사하세요
3. 커뮤니티 피드백을 확인하세요
4. 전문가의 조언을 구하세요

**투자에는 항상 위험이 따릅니다. 잃을 수 있는 금액만 투자하세요.**
