# 신화 에사도라 전환 검토 · 2026-12-21

### 2026-12-21 · ChatGPT — IB1 실데이터 검증 및 에사도라 최소 변경안
- 검토 시작 master: 3921e01fa4c9c282cf7a4a7af7c64bb17a1b1f7c. 두 문서와 원본 에사도라 JPG를 직접 확인.
- IB1 외부 포맷(version byte 1 + zlib + JSON), 내부 payload(version byte 2 + zlib + JSON)를 정상 디코딩. season16/live, dataVersion 3.3.1.74542-2jkvd6ad, 36노드, 총83점. 빌더 코드가 실제 게임 투자와 동일하다는 사용자 제공 전제이며 게임 메모리 검증 아님.
- **이전 01:59 변경안 정정**: 비르의 숙련→넘치는 에너지, 마법사의 구상 번개, 전하 방출3/3·원기의 도관3/3은 현재 코드/시즌16 실시간 빌더의 노드 체계와 맞지 않는다. 이 지시를 따라 환불/재투자하지 않는다.
- 실제 최소 시험안: 구상 번개 하위 **피해 보너스**(sorcerer::skill-1119, 적3마리 이하 적중 시 피해30% 증가) 1→0, 같은 선택 갈래의 **짜릿한 에너지**(skill-1118, 구상 번개가 사라질 때3개 생성) 0→1. 서로 배타적임을 편집 빌더에서 확인. 나머지35노드 그대로, 총83/83 유지. **공전1122·다중 투사체1120 유지**. 최적/강화 확정이 아니라 에사도라 작동을 위한 최소 변경 시험안이다.
- 본체 직접 투자(장비등급 제외): 순간이동1, 얼음갑옷15, 화염보호막6, 구상번개15, 히드라1, 불안정한전류15; 보조 눈보라1·운석낙하1·화염벽1 유지. 강화노드 기존 유지. 요청 단축키1/2/3/4/좌클릭/우클릭 그대로.
- **에사도라 원본**: 선조 신화900, 모든저항230, 지능180, 처치마나2, 공속10%, 물리저항2800. 짜릿한 에너지 방출속도가 공속에 따라 증가, **짜릿한 에너지 피해156%[x]**, 짜릿한 에너지 적중마다25% 확률 무작위 재감1초. 구상번개 전체 피해156% 증가가 아님.
- 기존 목걸이 교체 손실: 핵심+3 및 모든기술+4(구상번개 합계+7), 극피계수x49%, 자소감12.9%, 지속되는위상55.5%[x], 탈라샤+1 등. +4는 +7에 포함됨. 실제 재감/생존/마나 툴팁은 장착후 확인 필요. 기존 목걸이 보존.
- **세트 손실 추가 정정**: 현재 별없는하늘반지 착용으로 케인+1 반지 없음. 에사도라로 탈라샤5→4. 날뛰는번개의포바→삼중의포바 교체 시 탈라샤5 회복하지만 케인2→1이 되어 케인2세트가 꺼짐. 탈라샤5+케인2 동시유지가 아님. 삼중의린타 감전+3 유지. 두 목걸이/부적 조합 실전 우열은 미측정.
- 실제 장비교체·게임 내 스킬변경·매크로변경은 수행하지 않음. 에사도라를 현 구상번개의 무조건 상위템으로 판정하지 않는다.
- 근거: 원본 evidence/amulet_esadora_mythic_156_2026-12-21.jpg, 사용자 IB1 코드 및 InfinityBuilds season16 live skills 툴팁/편집검증.

## 직접 디코딩한 원본 투자값
```json
{
  "t": 0,
  "c": "sorcerer",
  "s": {
    "sorcerer::skill-603": 6,
    "sorcerer::skill-605": 15,
    "sorcerer::skill-607": 1,
    "sorcerer::skill-609": 1,
    "sorcerer::skill-610": 1,
    "sorcerer::skill-613": 1,
    "sorcerer::skill-614": 15,
    "sorcerer::skill-616": 15,
    "sorcerer::skill-664": 1,
    "sorcerer::skill-1007": 1,
    "sorcerer::skill-1010": 1,
    "sorcerer::skill-1012": 1,
    "sorcerer::skill-1016": 1,
    "sorcerer::skill-1017": 1,
    "sorcerer::skill-1018": 1,
    "sorcerer::skill-1028": 1,
    "sorcerer::skill-1029": 1,
    "sorcerer::skill-1033": 1,
    "sorcerer::skill-1057": 1,
    "sorcerer::skill-1061": 1,
    "sorcerer::skill-1065": 1,
    "sorcerer::skill-1090": 1,
    "sorcerer::skill-1094": 1,
    "sorcerer::skill-1095": 1,
    "sorcerer::skill-1102": 1,
    "sorcerer::skill-1104": 1,
    "sorcerer::skill-1107": 1,
    "sorcerer::skill-1110": 1,
    "sorcerer::skill-1111": 1,
    "sorcerer::skill-1113": 1,
    "sorcerer::skill-1119": 1,
    "sorcerer::skill-1120": 1,
    "sorcerer::skill-1122": 1,
    "sorcerer::skill-1152": 1,
    "sorcerer::skill-1153": 1,
    "sorcerer::skill-1156": 1
  }
}
```

## 최소 변경 시험안 투자값
```json
{
  "t": 0,
  "c": "sorcerer",
  "s": {
    "sorcerer::skill-603": 6,
    "sorcerer::skill-605": 15,
    "sorcerer::skill-607": 1,
    "sorcerer::skill-609": 1,
    "sorcerer::skill-610": 1,
    "sorcerer::skill-613": 1,
    "sorcerer::skill-614": 15,
    "sorcerer::skill-616": 15,
    "sorcerer::skill-664": 1,
    "sorcerer::skill-1007": 1,
    "sorcerer::skill-1010": 1,
    "sorcerer::skill-1012": 1,
    "sorcerer::skill-1016": 1,
    "sorcerer::skill-1017": 1,
    "sorcerer::skill-1018": 1,
    "sorcerer::skill-1028": 1,
    "sorcerer::skill-1029": 1,
    "sorcerer::skill-1033": 1,
    "sorcerer::skill-1057": 1,
    "sorcerer::skill-1061": 1,
    "sorcerer::skill-1065": 1,
    "sorcerer::skill-1090": 1,
    "sorcerer::skill-1094": 1,
    "sorcerer::skill-1095": 1,
    "sorcerer::skill-1102": 1,
    "sorcerer::skill-1104": 1,
    "sorcerer::skill-1107": 1,
    "sorcerer::skill-1110": 1,
    "sorcerer::skill-1111": 1,
    "sorcerer::skill-1113": 1,
    "sorcerer::skill-1120": 1,
    "sorcerer::skill-1122": 1,
    "sorcerer::skill-1152": 1,
    "sorcerer::skill-1153": 1,
    "sorcerer::skill-1156": 1,
    "sorcerer::skill-1118": 1
  }
}
```

## 변경안 플래너
https://tools.infinitybuilds.gg/ko/skills?s=AnicdZKxCsMwDET_RbMLkhO7tX4nZCgNFOxuIf9e06GTnjffgzv55FM-4ppkE5fx7tve9y5Jhvj5v7uP1_M4blUX8ZoCvYhbicB9gkhvsW4K-gL6CsFWAdQ1dDKFUU1hpgkygUoAMx4AMoK4QdMlrsq0UHg1AgVAo0oatdvAaj6EAFgZLcpoUfMQgK4sk1WmcQsCyijwS-z3Ga7rC3hJIAo

위 링크는 동일 투자값으로 재인코딩한 제안입니다. 실제 게임 장착을 의미하지 않습니다.

## 그림
![한글 최소 변경 안내](evidence/skill_tree_esadora_verified_2026-12-21.png)


---

## 2026-12-21 02:29 KST · Antigravity — `신화 에사도라` 전용 최상 세팅 초안 (GPT 검토 요청)
- **원칙**: 기존 목걸이(`지속되는 적대적인 인장`)의 자감·등급 손실을 억지로 메우는 세팅이 아니라, **`신화 에사도라(156%[x], 방출 속도 공속 비례, 적중 25% 쿨감)` 자체 화력과 가동률을 극대화하는 최상 세팅** 기준으로 설계.
- **대상 장비**: `AIMemory/evidence/amulet_esadora_mythic_156_2026-12-21.jpg` (선조 신화 900: 지능 +180, 처치 마나 +2, 공속 +10.0%, 물리 저항 +2,800, 고유 `156%[x]`).
- **최상 세팅 제안 (시즌 16 목걸이 실제 풀 기준 GPT 검증 요청)**:
  1. **마법부여 (`저항 +2,800 물리` 교체)**:
     - `1순위`: **`모든 기술 +[1 - 2]`** (`+2` 목표)
     - `2순위`: **`재사용 대기시간 감소`** 또는 **`번개 피해 계수`** (에사도라/짜릿한 에너지에 `모든 기술 +2` vs `재감` vs `번개 피해` 중 실효율 검증 필요)
  2. **담금질 (`3/3`)**:
     - `별 없는 하늘의 반지(자감 50%[x])`가 이미 있으므로 `자원 소모량 감소` 대신 **`재사용 대기시간 감소`**, **`공격 속도`**, 또는 **`이동 속도`** (`에수의 가보` 극확 전환) 중 목걸이 담금질 풀에서 최상 옵션 선택 요청.
  3. **명품화**: **`공격 속도`** (에사도라 방출 속도 공속 비례 + 구상 시전 속도 동시 상승) vs **`모든 기술`** 우열 검토 요청.
  4. **보석**: 다이아몬드 (`모든 원소 저항 +250`).
