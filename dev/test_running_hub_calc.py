#!/usr/bin/env python3
"""데일리 툴 허브(running-hub) 계산식 검증 (assets/calc.js 를 V8에서 직접 실행).

사용: python3 dev/test_running_hub_calc.py   (저장소 루트에서 실행)
      cd dev && python3 test_running_hub_calc.py  (dev/ 안에서 실행해도 동일)
"""
import os
import sys

from py_mini_racer import py_mini_racer as mr

BASE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))  # 저장소 루트
CALC = os.path.join(BASE, "assets", "calc.js")

ctx = mr.MiniRacer()
with open(CALC, encoding="utf-8") as f:
    ctx.eval(f.read())

failures = []
passed = 0


def js(expr):
    return ctx.eval(expr)


def check(label, got, want, tol=None):
    global passed
    ok = False
    if tol is None:
        ok = got == want
    else:
        ok = isinstance(got, (int, float)) and abs(got - want) <= tol
    if ok:
        passed += 1
    else:
        failures.append(f"{label}: got={got!r} want={want!r}" + (f" (±{tol})" if tol else ""))


def main():
    if js("typeof RH") != "object":
        print("RH 라이브러리를 불러오지 못했습니다.")
        return 1

    # --- 표기 ---
    check("formatPace(300)", js("RH.formatPace(300)"), "5:00")
    check("formatPace(341.3)", js("RH.formatPace(341.3)"), "5:41")
    check("formatTime(3000)", js("RH.formatTime(3000)"), "50:00")
    check("formatHms(12600)", js("RH.formatHms(12600)"), "3:30:00")
    check("formatHms(0)", js("RH.formatHms(0)"), "0:00:00")
    check("hmsToSec(4,0,0)", js("RH.hmsToSec(4,0,0)"), 14400)
    check("parseTime('1:45:00')", js("RH.parseTime('1:45:00')"), 6300)

    # --- 페이스 ↔ 기록 ---
    check("풀 3:30 페이스", js("RH.formatPace(12600/42.195)"), "4:59")
    check("풀 4:00 페이스", js("RH.formatPace(14400/42.195)"), "5:41")
    check("10K 50분 페이스", js("RH.formatPace(3000/10)"), "5:00")
    check("5:00/km 마일", js("RH.formatPace(RH.toMilePace(300))"), "8:03")
    check("5:00/km 속도", js("Math.round(RH.toKmh(300)*10)/10"), 12.0)

    # --- VDOT ---
    check("VDOT(10K 50:00)", js("RH.vdotFromRace(10000,3000)"), 40.01, 0.05)
    check("VDOT(5K 20:00)", js("RH.vdotFromRace(5000,1200)"), 49.81, 0.05)
    check("VDOT(하프 2:00)", js("RH.vdotFromRace(21097.5,7200)"), 36.46, 0.05)
    check("VDOT(풀 4:00)", js("RH.vdotFromRace(42195,14400)"), 37.90, 0.05)
    check("VDOT(풀 3:00)", js("RH.vdotFromRace(42195,10800)"), 53.53, 0.05)

    check("VDOT 50 → 풀", js("RH.formatHms(RH.raceTimeForVdot(50,42195))"), "3:10:40")
    check("VDOT 40 → 10K", js("RH.formatTime(RH.raceTimeForVdot(40,10000))"), "50:01")
    check("VDOT 60 → 5K", js("RH.formatTime(RH.raceTimeForVdot(60,5000))"), "17:03")
    check("VDOT(10K 50:00) 왕복", js("RH.formatTime(RH.raceTimeForVdot(RH.vdotFromRace(10000,3000),10000))"), "50:00")

    zones = js("JSON.stringify(RH.zonesForVdot(50))")
    import json
    z = json.loads(zones)
    check("존 개수", len(z), 5)
    check("존 순서", [x["key"] for x in z], ["E", "M", "T", "I", "R"])
    # VDOT 50 기준 대니얼스 표 근사값
    check("E 느린쪽 ≈ 5:52", js("RH.formatPace(RH.zonesForVdot(50)[0].paceLo)"), "5:52")
    check("E 빠른쪽 ≈ 4:54", js("RH.formatPace(RH.zonesForVdot(50)[0].paceHi)"), "4:54")
    check("M ≈ 4:25~4:50", js("RH.formatPace(RH.zonesForVdot(50)[1].paceHi)"), "4:25")
    check("T ≈ 4:15", js("RH.formatPace(RH.zonesForVdot(50)[2].paceHi)"), "4:15")
    check("I ≈ 3:50", js("RH.formatPace(RH.zonesForVdot(50)[3].paceHi)"), "3:50")
    check("R 빠른쪽 ≈ 3:29", js("RH.formatPace(RH.zonesForVdot(50)[4].paceHi)"), "3:29")
    check("R 느린쪽 ≈ 3:39", js("RH.formatPace(RH.zonesForVdot(50)[4].paceLo)"), "3:39")
    for zone in z:
        if not zone["paceHi"] < zone["paceLo"]:
            failures.append(f"존 {zone['key']} 페이스 범위 역전")

    check("존은 VDOT에 단조(50<60 빠름)",
          js("RH.zonesForVdot(60)[2].paceHi < RH.zonesForVdot(50)[2].paceHi"), True)

    # --- 러닝 레벨 (VDOT 구간) ---
    check("레벨(VDOT 20)", js("RH.vdotTier(20).label"), "입문 러너")
    check("레벨(VDOT 29)", js("RH.vdotTier(29).label"), "입문 러너")
    check("레벨(VDOT 30)", js("RH.vdotTier(30).label"), "기초 러너")
    check("레벨(VDOT 37)", js("RH.vdotTier(37).label"), "기초 러너")
    check("레벨(VDOT 38)", js("RH.vdotTier(38).label"), "중급 러너")
    check("레벨(VDOT 44)", js("RH.vdotTier(44).label"), "중급 러너")
    check("레벨(VDOT 45)", js("RH.vdotTier(45).label"), "상급 러너")
    check("레벨(VDOT 52)", js("RH.vdotTier(52).label"), "상급 러너")
    check("레벨(VDOT 53)", js("RH.vdotTier(53).label"), "마스터 러너")
    check("레벨(VDOT 90)", js("RH.vdotTier(90).label"), "마스터 러너")
    check("레벨 없음(0)", js("RH.vdotTier(0) === null"), True)
    check("레벨 없음(문자)", js("RH.vdotTier('abc') === null"), True)
    # 10K 50:00 → VDOT 40 → 중급, 5K 25:00 → VDOT 38 → 중급, 하프 2:00 → VDOT 36 → 기초
    check("10K 50:00 레벨", js("RH.vdotTier(Math.round(RH.vdotFromRace(10000,3000))).label"), "중급 러너")
    check("하프 2:00 레벨", js("RH.vdotTier(Math.round(RH.vdotFromRace(21097.5,7200))).label"), "기초 러너")
    check("풀 3:30 레벨", js("RH.vdotTier(Math.round(RH.vdotFromRace(42195,12600))).label"), "상급 러너")
    check("풀 3:00 레벨", js("RH.vdotTier(Math.round(RH.vdotFromRace(42195,10800))).label"), "마스터 러너")
    check("중급 레벨 안내", js("RH.vdotTier(40).note.indexOf('서브4') >= 0"), True)

    # --- 스플릿 ---
    check("이븐 스플릿 합계", js("Math.round(RH.buildSplitPlan(42.195,14400,0,5).totalSec)"), 14400)
    check("네거티브 합계", js("Math.round(RH.buildSplitPlan(42.195,14400,-2,5).totalSec)"), 14400)
    check("포지티브 합계", js("Math.round(RH.buildSplitPlan(42.195,14400,2,5).totalSec)"), 14400)
    check("풀 구간 수(5km)", js("RH.buildSplitPlan(42.195,14400,0,5).rows.length"), 9)
    check("10K 구간 수", js("RH.buildSplitPlan(10,3000,0,5).rows.length"), 2)
    check("하프 구간 수", js("RH.buildSplitPlan(21.0975,7200,0,5).rows.length"), 5)
    check("전반 페이스(-2%)", js("Math.round(RH.buildSplitPlan(42.195,14400,-2,5).firstPace)"), 348)
    check("후반 페이스(-2%)", js("Math.round(RH.buildSplitPlan(42.195,14400,-2,5).secondPace)"), 334)
    check("첫 구간 누적", js("RH.formatHms(RH.buildSplitPlan(42.195,14400,-2,5).rows[0].cumSec)"),
          js("RH.formatHms(5*14400/42.195*1.02)"))
    check("마지막 행이 최종", js("RH.buildSplitPlan(42.195,14400,-2,5).rows.slice(-1)[0].isFinal"), True)
    check("하프 통과(-2%)", js("RH.formatTime(RH.buildSplitPlan(42.195,14400,-2,5).halfSec)"), "2:02:24")
    check("포지티브는 전반이 빠름",
          js("RH.buildSplitPlan(42.195,14400,2,5).firstPace < RH.buildSplitPlan(42.195,14400,2,5).secondPace"),
          True)

    # --- 보급 ---
    check("탄수화물(4시간)", js("RH.carbTargets(240).target"), 60)
    check("탄수화물(50분)", js("RH.carbTargets(50).target"), 30)
    check("탄수화물(90분)", js("RH.carbTargets(90).target"), 45)
    check("수분 65kg 18℃", js("RH.fluidTargets(65,18).target"), 450)
    check("수분 65kg 30℃", js("RH.fluidTargets(65,30).target"), 600)
    check("수분 65kg 5℃", js("RH.fluidTargets(65,5).target"), 350)
    check("나트륨 600ml 30℃", js("RH.sodiumTargets(600,30).target"), 350)

    plan = json.loads(js("JSON.stringify(RH.buildFuelPlan({distanceKm:42.195,totalSec:14400,weightKg:65,tempC:18,gelCarbs:25}))"))
    check("젤 개수(4시간)", plan["gelCount"], 10)
    check("총 탄수화물", plan["totalCarbs"], 240)
    check("총 수분", plan["fluidTotal"], 1800)
    check("시간당 수분", plan["fluid"]["target"], 450)
    check("타임라인 비어있지 않음", len(plan["timeline"]) > 0, True)
    kms = [t["km"] for t in plan["timeline"]]
    check("타임라인 정렬", kms == sorted(kms), True)
    check("모든 이벤트가 코스 안", all(0 < k < 42.195 for k in kms), True)

    short = json.loads(js("JSON.stringify(RH.buildFuelPlan({distanceKm:10,totalSec:3000,weightKg:65,tempC:18,gelCarbs:25}))"))
    check("10K 젤 개수", short["gelCount"], 1)

    # --- 심박수 존 ---
    check("HRmax(35세)", js("RH.hrMaxFromAge(35)"), 183.5, 0.01)
    check("HRmax(0세)", js("RH.hrMaxFromAge(0)"), 0)
    check("HRR(185,60)", js("RH.hrReserve(185,60)"), 125)
    check("HRR 역전", js("RH.hrReserve(60,80)"), 0)
    hr = json.loads(js("JSON.stringify(RH.hrZones({hrMax:183.5,rhr:60}))"))
    check("존 개수(HR)", len(hr), 5)
    check("존 키(HR)", [z["key"] for z in hr], [1, 2, 3, 4, 5])
    check("Z1 Karvonen 하한", hr[0]["karvLo"], 121.75, 0.05)
    check("Z2 Karvonen 하한", hr[1]["karvLo"], 134.1, 0.05)
    check("Z2 Karvonen 상한", hr[1]["karvHi"], 146.45, 0.05)
    check("Z2 %HRmax 하한", hr[1]["maxLo"], 110.1, 0.05)
    check("Z5 Karvonen 상한=HRmax", hr[4]["karvHi"], 183.5, 0.01)
    check("존 Karvonen 단조 증가", all(hr[i]["karvLo"] < hr[i + 1]["karvLo"] for i in range(4)), True)

    # --- 러닝화 수명 ---
    shoe = json.loads(js("JSON.stringify(RH.shoeLife({weeklyKm:40,type:'daily',weightKg:70,surface:'asphalt',currentKm:250}))"))
    check("데일리화 총수명", shoe["totalKm"], 700)
    check("남은 거리", shoe["remainingKm"], 450)
    check("남은 주", shoe["weeks"], 11.25, 0.01)
    check("사용률", shoe["pctUsed"], 35.71, 0.01)
    check("카본화 총수명", js("RH.shoeLife({weeklyKm:40,type:'carbon',weightKg:70,surface:'asphalt',currentKm:0}).totalKm"), 350)
    check("90kg 보정", js("RH.shoeLife({weeklyKm:40,type:'daily',weightKg:95,surface:'asphalt',currentKm:0}).totalKm"), 560)
    check("트레일 보정", js("RH.shoeLife({weeklyKm:40,type:'daily',weightKg:70,surface:'trail',currentKm:0}).totalKm"), 630)
    check("수명 초과", js("RH.shoeLife({weeklyKm:40,type:'carbon',weightKg:70,surface:'asphalt',currentKm:400}).replaceBy"), True)

    # --- 케이던스·보폭 ---
    check("보폭(180,5:30)", js("RH.strideCmFromCadence(180,330)"), 101.01, 0.02)
    check("페이스(180,110cm)", js("RH.paceFromCadenceStride(180,110)"), 303.03, 0.02)
    cad = json.loads(js("JSON.stringify(RH.cadenceSummary({spm:180,paceSecPerKm:330,heightCm:170}))"))
    check("케이던스 요약 보폭", cad["strideCm"], 101.01, 0.02)
    check("케이던스 요약 10K", cad["times"][0]["seconds"], 3300, 0.01)
    check("키 대비 비율", cad["ratio"], 59.41, 0.02)
    check("잘못된 입력 보폭", js("RH.strideCmFromCadence(0,330)"), 0)

    # --- 날씨 보정 ---
    check("이슬점(28,70)", js("RH.dewPoint(28,70)"), 22.0, 0.05)
    check("이슬점(15,50)", js("RH.dewPoint(15,50)"), 4.66, 0.05)
    heat = json.loads(js("JSON.stringify(RH.heatPenalty(28,70))"))
    check("저하율(28,70)", heat["pct"], 5.2, 0.01)
    check("쾌적(15,50)", js("RH.heatPenalty(15,50).pct"), 0)
    check("저하율(30,70)", js("RH.heatPenalty(30,70).pct"), 6.0, 0.01)
    check("한파(-5)", js("RH.heatPenalty(-5,60).pct"), 1.0, 0.01)
    wp = json.loads(js("JSON.stringify(RH.weatherPace(330,28,70))"))
    check("보정 페이스", wp["adjustedPace"], 347.16, 0.05)
    check("10K 보정 시간", wp["times"][0]["adjusted"], 3471.6, 0.5)
    check("열지수>기온", js("RH.heatIndex(30,70) > 30"), True)

    # --- 테이퍼링·증량 ---
    check("테이퍼 비율(3주)", js("JSON.stringify(RH.taperRatios(3))"), "[0.75,0.5,0.3]")
    check("테이퍼 비율(2주)", js("JSON.stringify(RH.taperRatios(2))"), "[0.65,0.35]")
    tp = json.loads(js("JSON.stringify(RH.taperPlan(50,3))"))
    check("테이퍼 3행", [r["km"] for r in tp], [37.5, 25, 15])
    check("테이퍼 비중", [r["pct"] for r in tp], [75, 50, 30])
    check("테이퍼 주만 남음", js("RH.taperPlan(50,1)[0].km"), 15)
    check("테이퍼 없음", js("RH.taperPlan(50,0).length"), 0)
    prog = json.loads(js("JSON.stringify(RH.buildProgression(30,4,10))"))
    check("증량 4주", [r["km"] for r in prog], [33, 36.5, 40, 44])
    check("증량 장거리", prog[3]["longRunKm"], 14)
    check("대회까지 일수", js("RH.daysBetween('2026-12-27','2026-12-04')"), 23)
    check("대회까지 주", js("RH.weeksUntilRace('2026-12-27','2026-12-04')"), 4)

    # --- 경계값 ---
    check("0 입력 페이스", js("RH.formatPace(0)"), "--:--")
    check("음수 거리 스플릿", js("RH.buildSplitPlan(0,3600,0,5).rows.length"), 0)
    check("VDOT 0", js("RH.vdotFromRace(0,0)"), 0)
    check("스플릿 pct 제한", js("RH.buildSplitPlan(21.0975,7200,-50,5).totalSec") > 7000, True)

    # --- 도구 간 연결 (URL 쿼리 파라미터) ---
    check("readQuery dist", js("RH.readQuery('?dist=10k&time=3000').dist"), "10k")
    check("readQuery time", js("RH.readQuery('?dist=10k&time=3000').time"), "3000")
    check("readQuery ? 없이", js("RH.readQuery('pace=300').pace"), "300")
    check("readQuery 빈 문자열", js("Object.keys(RH.readQuery('')).length"), 0)
    check("readQuery 한글 디코드", js("RH.readQuery('?q=%ED%95%98%ED%94%84').q"), "하프")
    check("buildQuery", js("RH.buildQuery({dist:'10k',time:3000})"), "?dist=10k&time=3000")
    check("buildQuery 빈 값 생략", js("RH.buildQuery({dist:'10k',time:''})"), "?dist=10k")
    check("buildQuery 빈 객체", js("RH.buildQuery({})"), "")
    check("parseSecondsParam 초", js("RH.parseSecondsParam('3000')"), 3000)
    check("parseSecondsParam 시분초", js("RH.parseSecondsParam('1:45:00')"), 6300)
    check("parseSecondsParam 분초", js("RH.parseSecondsParam('50:00')"), 3000)
    check("parseSecondsParam 무효", js("RH.parseSecondsParam('abc') === null"), True)
    check("parseSecondsParam 0", js("RH.parseSecondsParam('0') === null"), True)
    check("parsePaceParam 분초", js("RH.parsePaceParam('5:00')"), 300)
    check("parsePaceParam 초", js("RH.parsePaceParam('300')"), 300)
    check("parsePaceParam 범위 밖", js("RH.parsePaceParam('30') === null"), True)
    check("parseDistanceParam 키", js("RH.parseDistanceParam('half').km"), 21.0975, 0.0001)
    check("parseDistanceParam 숫자", js("RH.parseDistanceParam('15').key"), "custom")
    check("parseDistanceParam 무효", js("RH.parseDistanceParam('abc') === null"), True)
    check("parseDistanceParam 범위 밖", js("RH.parseDistanceParam('999') === null"), True)
    check("nearestDistanceKey(5)", js("RH.nearestDistanceKey(5)"), "5k")
    check("nearestDistanceKey(21)", js("RH.nearestDistanceKey(21)"), "half")
    check("nearestDistanceKey(30)", js("RH.nearestDistanceKey(30)"), "half")
    check("nearestDistanceKey(40)", js("RH.nearestDistanceKey(40)"), "full")
    check("equivalentTime(15K 70분 → 10K)", js("RH.formatTime(RH.equivalentTime(15,4200,10))"), "45:29")
    check("equivalentTime 왕복", js("Math.abs(RH.equivalentTime(15,RH.equivalentTime(10,2713,15),10)-2713) < 2"), True)
    check("equivalentTime 무효", js("RH.equivalentTime(0,0,10) === 0"), True)

    # --- 2027 대회 프리셋 ---
    races = json.loads(js("JSON.stringify(RH.RACES)"))
    check("대회 프리셋 개수", len(races), 10)
    check("대회 id 중복 없음", len({r["id"] for r in races}), len(races))
    check("대회 상태 값", sorted({r["status"] for r in races}), ["confirmed", "expected"])
    check("대회 날짜 형식", all(len(r["date"]) == 10 and r["date"][4] == "-" for r in races), True)
    check("대회 종목은 DISTANCES 키", all(set(r["dists"]) <= {"5k", "10k", "half", "full"} for r in races), True)
    check("대회 기본 종목 포함", all(r["defaultDist"] in r["dists"] for r in races), True)
    check("확정 대회 수", len([r for r in races if r["status"] == "confirmed"]), 7)

    confirmed = {r["id"]: r["date"] for r in races if r["status"] == "confirmed"}
    check("대구마라톤 2/28", confirmed.get("daegu"), "2027-02-28")
    check("경기수원하프 2/28", confirmed.get("suwon"), "2027-02-28")
    check("서울마라톤 3/21", confirmed.get("seoul"), "2027-03-21")
    check("태화강 3/27", confirmed.get("taehwa"), "2027-03-27")
    check("합천벚꽃 3/28", confirmed.get("hapcheon"), "2027-03-28")
    check("영주소백산 4/4", confirmed.get("yeongju"), "2027-04-04")
    check("인천 K 4/11", confirmed.get("incheon"), "2027-04-11")
    check("춘천은 미확정", js("RH.raceById('chuncheon').status"), "expected")
    check("raceById('seoul').name", js("RH.raceById('seoul').name"), "서울마라톤")
    check("raceById 미지원 id", js("RH.raceById('nope') === null"), True)
    check("raceById 빈 값", js("RH.raceById('') === null"), True)

    # --- 날짜 도우미 ---
    check("formatDateKo", js("RH.formatDateKo('2027-03-21')"), "3/21 (일)")
    check("formatDateLongKo", js("RH.formatDateLongKo('2027-03-21')"), "2027년 3월 21일 (일)")
    check("formatDateKo 무효", js("RH.formatDateKo('2027-13-40')"), "")
    check("formatDateYmdKo", js("RH.formatDateYmdKo('2027-03-21')"), "2027.3.21 (일)")
    check("formatDateYmdKo 무효", js("RH.formatDateYmdKo('2027-13-40')"), "")
    check("addDaysStr 음수", js("RH.addDaysStr('2027-03-21',-3)"), "2027-03-18")
    check("addDaysStr 월 경계", js("RH.addDaysStr('2027-03-01',-1)"), "2027-02-28")
    check("addDaysStr 연 경계", js("RH.addDaysStr('2027-01-01',-1)"), "2026-12-31")
    check("parsedayStr 무효", js("RH.parseDayStr('3/21') === null"), True)

    # --- 대회 준비 일정 ---
    sch = json.loads(js("JSON.stringify(RH.raceSchedule('2027-03-21','2026-12-07'))"))
    check("D-Day 일수", sch["days"], 104)
    check("D-Day 라벨", sch["ddayLabel"], "D-104")
    check("남은 주", sch["weeks"], 15)
    check("테이퍼 주수", sch["planWeeks"], 3)
    check("테이퍼링 시작(월요일)", sch["taperStart"], "2027-03-01")
    check("카보로딩 시작(3일 전)", sch["carbStart"], "2027-03-18")
    check("지나지 않음", sch["passed"], False)
    check("당일 라벨", js("RH.raceSchedule('2027-03-21','2027-03-21').ddayLabel"), "D-DAY")
    later = json.loads(js("JSON.stringify(RH.raceSchedule('2027-03-21','2027-03-25'))"))
    check("지난 대회 라벨", later["ddayLabel"], "D+4")
    check("지난 대회 판정", later["passed"], True)
    check("지난 대회 테이퍼 없음", later["taperStart"], "")
    check("raceSchedule 무효", js("RH.raceSchedule('') === null"), True)

    # --- 결과 카드 스펙 ---
    card = json.loads(js("JSON.stringify(RH.paceCardSpec({pace:300,vdot:40,sub:'10K · 50:00 목표',rows:[{label:'5K',km:5},{label:'10K',km:10}]}))"))
    check("카드 도구명", card["tool"], "러닝 페이스 계산기")
    check("카드 헤드라인", card["headline"], "5:00")
    check("카드 단위", card["unit"], "/km")
    check("카드 마일 페이스", card["metrics"][0]["value"], "8:03 /mi")
    check("카드 속도", card["metrics"][1]["value"], "12.0 km/h")
    check("카드 VDOT", card["metrics"][2]["value"], "40")
    check("카드 행 수", len(card["rows"]), 2)
    check("카드 5K 통과", card["rows"][0]["value"], "25:00")
    check("카드 워터마크", card["footer"], "데일리 툴 허브 · collegeedang.github.io")
    check("카드 VDOT 없을 때", js("RH.paceCardSpec({pace:300}).metrics[2].label"), "1km 페이스")
    check("카드 페이스 없음", js("RH.paceCardSpec({pace:0}) === null"), True)

    vcard = json.loads(js("JSON.stringify(RH.vdotCardSpec({vdot:40,sub:'10K · 50:00'}))"))
    check("VDOT 카드 헤드라인", vcard["headline"], "40")
    check("VDOT 카드 단위", vcard["unit"], "VDOT")
    check("VDOT 카드 존 5행", len(vcard["rows"]), 5)
    check("VDOT 카드 첫 존", vcard["rows"][0]["label"], "이지 (Easy)")
    check("VDOT 카드 이지 페이스", vcard["metrics"][0]["value"], "6:25 /km")
    check("VDOT 카드 없음", js("RH.vdotCardSpec({vdot:0}) === null"), True)

    scard = json.loads(js("JSON.stringify(RH.splitCardSpec({plan:RH.buildSplitPlan(42.195,14400,-2,5),sub:'풀코스 · 네거티브 2%'}))"))
    check("스플릿 카드 기록", scard["headline"], "4:00:00")
    check("스플릿 카드 행 수", len(scard["rows"]), 9)
    check("스플릿 카드 전반", scard["metrics"][0]["value"], "5:48 /km")
    check("스플릿 카드 하프", scard["metrics"][2]["value"], "2:02:24")
    check("스플릿 카드 첫 구간", scard["rows"][0]["label"], "0K–5K")
    check("스플릿 카드 없음", js("RH.splitCardSpec({}) === null"), True)

    # --- 트레드밀 경사 환산 (ACSM 러닝 대사 방정식) ---
    check("트레드밀 12km/h·5% VO2", js("RH.treadmillVo2(12,5)"), 52.5, 0.01)
    check("트레드밀 12km/h·0% VO2", js("RH.treadmillVo2(12,0)"), 43.5, 0.01)
    check("VO2 52.5 경사 0% 속도", js("RH.treadmillSpeedForVo2(52.5,0)"), 14.7, 0.01)
    check("VO2 52.5 경사 1% 속도(야외 평지 환산)", js("RH.treadmillSpeedForVo2(52.5,1)"), 14.07, 0.01)
    check("VO2 52.5 경사 5% 속도", js("RH.treadmillSpeedForVo2(52.5,5)"), 12.0, 0.01)

    tread = json.loads(js("JSON.stringify(RH.treadmillSummary({mode:'tread',speedKmh:12,inclinePct:5}))"))
    check("트레드밀 모드 환산 페이스", js("RH.formatPace(RH.treadmillSummary({mode:'tread',speedKmh:12,inclinePct:5}).eqPaceSec)"), "4:16")
    check("트레드밀 모드 환산 속도", round(tread["eqSpeedKmh"], 1), 14.1)
    check("트레드밀 모드 경사 부담", round(tread["loadPct"], 1), 20.7)
    check("트레드밀 모드 경사 0% 행", js("RH.formatPace(RH.treadmillSummary({mode:'tread',speedKmh:12,inclinePct:5}).grades[0].eqPaceSec)"), "5:14")
    check("트레드밀 모드 경사 10% 행", js("RH.formatPace(RH.treadmillSummary({mode:'tread',speedKmh:12,inclinePct:5}).grades[7].eqPaceSec)"), "3:36")
    check("트레드밀 모드 5K 환산", js("RH.formatTime(RH.treadmillSummary({mode:'tread',speedKmh:12,inclinePct:5}).times[0].eqSec)"), "21:20")
    check("트레드밀 모드 속도 0", js("RH.treadmillSummary({mode:'tread',speedKmh:0,inclinePct:5}).eqPaceSec"), 0)

    outdoor = json.loads(js("JSON.stringify(RH.treadmillSummary({mode:'outdoor',paceSecPerKm:330,inclinePct:1}))"))
    check("야외 모드 트레드밀 속도", round(outdoor["speedKmh"], 1), 10.9)
    check("야외 모드 트레드밀 페이스", js("RH.formatPace(RH.treadmillSummary({mode:'outdoor',paceSecPerKm:330,inclinePct:1}).paceSec)"), "5:30")
    check("야외 모드 환산 페이스 유지", outdoor["eqPaceSec"], 330.0, 0.01)
    check("야외 모드 경사 0% 속도", round(json.loads(js("JSON.stringify(RH.treadmillSummary({mode:'outdoor',paceSecPerKm:330,inclinePct:1}).grades[0])"))["speedKmh"], 1), 11.4)
    check("야외 모드 페이스 0", js("RH.treadmillSummary({mode:'outdoor',paceSecPerKm:0,inclinePct:1}).speedKmh"), 0)

    print(f"통과 {passed}건 / 실패 {len(failures)}건")
    if failures:
        print("\n실패 목록:")
        for f in failures:
            print("  - " + f)
        return 1
    print("계산식 검증 통과 ✔")
    return 0


if __name__ == "__main__":
    sys.exit(main())
