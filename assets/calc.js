/* ==========================================================================
   데일리 툴 허브 · 공통 계산 라이브러리
   - DOM에 의존하지 않는 순수 함수 모음 (브라우저에서는 window.RH)
   - 외부 라이브러리 없음 / ES5 문법 (구형 브라우저·테스트 환경 호환)
   ========================================================================== */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  } else {
    root.RH = api;
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var KM_PER_MILE = 1.609344;
  var DISTANCES = {
    '5k': { key: '5k', label: '5K', km: 5, meters: 5000 },
    '10k': { key: '10k', label: '10K', km: 10, meters: 10000 },
    'half': { key: 'half', label: '하프 (21.0975km)', km: 21.0975, meters: 21097.5 },
    'full': { key: 'full', label: '풀코스 (42.195km)', km: 42.195, meters: 42195 }
  };

  // 거리별로 ‘현실적인’ 완주 시간 범위와 기본값(초).
  // 거리를 바꿀 때 기존 시간이 터무니없으면 기본값으로 되돌리는 데 쓴다.
  var TYPICAL_TIMES = {
    '5k': { sec: 1500, lo: 720, hi: 3000 },        // 25분 / 12분~50분
    '10k': { sec: 3000, lo: 1500, hi: 6000 },      // 50분 / 25분~100분
    'half': { sec: 6300, lo: 3300, hi: 12600 },    // 1:45 / 55분~3:30
    'full': { sec: 14400, lo: 6600, hi: 25200 }    // 4:00 / 1:50~7:00
  };

  function adjustTimeForDistance(key, currentSec) {
    var t = TYPICAL_TIMES[key];
    if (!t || !isNum(currentSec) || currentSec <= 0) return currentSec;
    if (currentSec >= t.lo && currentSec <= t.hi) return currentSec;
    return t.sec;
  }

  function clamp(v, lo, hi) {
    return Math.min(hi, Math.max(lo, v));
  }

  function pad2(n) {
    n = Math.floor(Math.abs(n));
    return (n < 10 ? '0' : '') + n;
  }

  function isNum(v) {
    return typeof v === 'number' && isFinite(v);
  }

  /* ---------------- 시간 · 페이스 표기 ---------------- */

  // 초/거리 → "5:12" 형식의 페이스
  function formatPace(secPerKm, fallback) {
    if (!isNum(secPerKm) || secPerKm <= 0) return fallback || '--:--';
    var r = Math.round(secPerKm);
    var h = Math.floor(r / 3600);
    var m = Math.floor((r % 3600) / 60);
    var s = r % 60;
    if (h > 0) return h + ':' + pad2(m) + ':' + pad2(s);
    return m + ':' + pad2(s);
  }

  // 누적 초 → "3:12:45" (1시간 미만이면 "48:20")
  function formatTime(totalSec, fallback) {
    if (!isNum(totalSec) || totalSec <= 0) return fallback || '--:--';
    var r = Math.round(totalSec);
    var h = Math.floor(r / 3600);
    var m = Math.floor((r % 3600) / 60);
    var s = r % 60;
    if (h > 0) return h + ':' + pad2(m) + ':' + pad2(s);
    return m + ':' + pad2(s);
  }

  // 항상 h:mm:ss 형태 (기록 비교용)
  function formatHms(totalSec, fallback) {
    if (!isNum(totalSec) || totalSec < 0) return fallback || '--:--:--';
    var r = Math.round(totalSec);
    var h = Math.floor(r / 3600);
    var m = Math.floor((r % 3600) / 60);
    var s = r % 60;
    return h + ':' + pad2(m) + ':' + pad2(s);
  }

  // "1:23:45", "83:45", "1:23:45.6" 같은 문자열 → 초
  function parseTime(str) {
    if (typeof str === 'number') return isFinite(str) ? str : 0;
    if (!str) return 0;
    var parts = String(str).trim().split(':').map(function (p) {
      return parseFloat(p.replace(',', '.'));
    });
    if (parts.some(function (p) { return isNaN(p); })) return 0;
    var sec = 0;
    for (var i = 0; i < parts.length; i++) {
      sec = sec * 60 + parts[i];
    }
    return sec;
  }

  function hmsToSec(h, m, s) {
    return (Number(h) || 0) * 3600 + (Number(m) || 0) * 60 + (Number(s) || 0);
  }

  function secToHms(totalSec) {
    var r = Math.max(0, Math.round(totalSec || 0));
    return {
      h: Math.floor(r / 3600),
      m: Math.floor((r % 3600) / 60),
      s: r % 60
    };
  }

  function paceFromTime(totalSec, km) {
    if (!isNum(totalSec) || !isNum(km) || km <= 0) return 0;
    return totalSec / km;
  }

  function timeFromPace(secPerKm, km) {
    if (!isNum(secPerKm) || !isNum(km)) return 0;
    return secPerKm * km;
  }

  function toMilePace(secPerKm) {
    return secPerKm * KM_PER_MILE;
  }

  function toKmh(secPerKm) {
    if (!isNum(secPerKm) || secPerKm <= 0) return 0;
    return 3600 / secPerKm;
  }

  /* ---------------- VDOT (Jack Daniels) ---------------- */

  // 달리기 지속 시간(분)에 따른 최대산소섭취량 사용률(%)
  function pctVo2maxAtMinutes(minutes) {
    if (!isNum(minutes) || minutes <= 0) return 0;
    return (
      0.8 +
      0.1894393 * Math.exp(-0.012778 * minutes) +
      0.2989558 * Math.exp(-0.1932605 * minutes)
    );
  }

  // 속도(m/min) → 산소섭취량(ml/kg/min)
  function vo2FromVelocity(vMetersPerMin) {
    return -4.6 + 0.182258 * vMetersPerMin + 0.000104 * vMetersPerMin * vMetersPerMin;
  }

  // 산소섭취량 → 속도(m/min)  (2차방정식의 양의 근)
  function velocityFromVo2(vo2) {
    var a = 0.000104;
    var b = 0.182258;
    var c = -(4.6 + vo2);
    var disc = b * b - 4 * a * c;
    if (disc < 0) return 0;
    return (-b + Math.sqrt(disc)) / (2 * a);
  }

  function vo2FromPace(secPerKm) {
    if (!isNum(secPerKm) || secPerKm <= 0) return 0;
    return vo2FromVelocity(60000 / secPerKm);
  }

  function paceFromVo2(vo2) {
    var v = velocityFromVo2(vo2);
    if (!v) return 0;
    return 60000 / v;
  }

  // 레이스 기록(m, 초) → VDOT
  function vdotFromRace(meters, seconds) {
    if (!isNum(meters) || !isNum(seconds) || meters <= 0 || seconds <= 0) return 0;
    var minutes = seconds / 60;
    var v = meters / minutes;
    var vo2 = vo2FromVelocity(v);
    var pct = pctVo2maxAtMinutes(minutes);
    if (pct <= 0) return 0;
    return vo2 / pct;
  }

  // VDOT → 특정 거리에서의 예상 기록(초). Daniels 역산(이분법)
  function raceTimeForVdot(vdot, meters) {
    if (!isNum(vdot) || vdot <= 0 || !isNum(meters) || meters <= 0) return 0;
    var lo = 120;          // 2분
    var hi = 12 * 3600;    // 12시간
    var mid, diff;
    for (var i = 0; i < 80; i++) {
      mid = (lo + hi) / 2;
      var minutes = mid / 60;
      var v = meters / minutes;
      diff = vo2FromVelocity(v) - vdot * pctVo2maxAtMinutes(minutes);
      if (diff > 0) {
        lo = mid;
      } else {
        hi = mid;
      }
    }
    return (lo + hi) / 2;
  }

  // VDOT → 훈련 존 (E/M/T/I/R)
  // %VDOT 범위는 Daniels의 훈련 강도 구간을 근사한 값입니다.
  function zonesForVdot(vdot) {
    if (!isNum(vdot) || vdot <= 0) return [];
    var v100 = velocityFromVo2(vdot);

    function band(loPct, hiPct) {
      return {
        paceLo: paceFromVo2(vdot * loPct), // 느린 쪽(초가 큼)
        paceHi: paceFromVo2(vdot * hiPct)  // 빠른 쪽(초가 작음)
      };
    }

    var e = band(0.59, 0.74);
    var m = band(0.75, 0.84);
    var t = band(0.83, 0.88);
    var i = band(0.95, 1.0);
    var rSlow = 60000 / (v100 * 1.05);
    var rFast = 60000 / (v100 * 1.1);

    return [
      {
        key: 'E', name: '이지 (Easy)', en: 'Easy / Recovery',
        desc: '대화가 가능한 회복주 · 유산소 기반',
        pctLabel: 'VDOT 59~74%',
        paceLo: e.paceLo, paceHi: e.paceHi
      },
      {
        key: 'M', name: '마라톤 (Marathon)', en: 'Marathon Pace',
        desc: '풀코스 목표 페이스 · 지구력 훈련',
        pctLabel: 'VDOT 75~84%',
        paceLo: m.paceLo, paceHi: m.paceHi
      },
      {
        key: 'T', name: '역치 (Threshold)', en: 'Tempo / Threshold',
        desc: '젖산 역치 향상 · 템포런 20~40분',
        pctLabel: 'VDOT 83~88%',
        paceLo: t.paceLo, paceHi: t.paceHi
      },
      {
        key: 'I', name: '인터벌 (Interval)', en: 'VO2max Interval',
        desc: '최대산소섭취량 향상 · 3~5분 반복',
        pctLabel: 'VDOT 95~100%',
        paceLo: i.paceLo, paceHi: i.paceHi
      },
      {
        key: 'R', name: '리피티션 (Repetition)', en: 'Speed / Repetition',
        desc: '스피드·러닝 이코노미 · 200~400m 반복',
        pctLabel: '100% 속도의 105~110%',
        paceLo: Math.max(rSlow, rFast), paceHi: Math.min(rSlow, rFast)
      }
    ];
  }

  /* ---------------- 러닝 레벨 (VDOT 구간) ---------------- */

  // VDOT 구간별 러닝 레벨. 마라톤 예상 기록(서브4·서브3:30·서브3)을 기준으로 나눈 참고 구간입니다.
  // 화면에 표시하는 VDOT(반올림 값)로 판정하므로 배지 숫자와 레벨 이름이 어긋나지 않습니다.
  var VDOT_TIERS = [
    { key: 'starter', max: 30, label: '입문 러너', note: '5K 완주를 목표로 하는 단계' },
    { key: 'basic', max: 38, label: '기초 러너', note: '주간 거리를 늘려 가는 단계' },
    { key: 'inter', max: 45, label: '중급 러너', note: '풀코스 서브4권 (4시간 이내)' },
    { key: 'advanced', max: 53, label: '상급 러너', note: '풀코스 서브3:30권 (3시간 30분 이내)' },
    { key: 'master', max: 999, label: '마스터 러너', note: '풀코스 서브3권 (3시간 이내)' }
  ];

  // VDOT → 러닝 레벨 객체. 범위를 벗어나면 null
  function vdotTier(vdot) {
    if (!isNum(vdot) || vdot <= 0) return null;
    for (var i = 0; i < VDOT_TIERS.length; i++) {
      if (vdot < VDOT_TIERS[i].max) return VDOT_TIERS[i];
    }
    return VDOT_TIERS[VDOT_TIERS.length - 1];
  }

  // VDOT → 거리별 예상 기록 목록
  function racePredictions(vdot) {
    var keys = ['5k', '10k', 'half', 'full'];
    return keys.map(function (k) {
      var d = DISTANCES[k];
      var sec = raceTimeForVdot(vdot, d.meters);
      return {
        key: k,
        label: d.label,
        km: d.km,
        seconds: sec,
        pace: paceFromTime(sec, d.km)
      };
    });
  }

  /* ---------------- 에너지젤 · 수분 ---------------- */

  // 지속 시간(분)에 따른 시간당 탄수화물 권장 범위(g)와 목표값
  // 목표값은 대회에서 무리 없이 실행할 수 있는 기본값(표준 30~60g/h)으로 잡고,
  // 범위의 상단은 위장 훈련이 된 러너가 시도할 수 있는 값으로 안내합니다.
  function carbTargets(durationMin) {
    var lo, hi, target;
    if (!isNum(durationMin) || durationMin <= 0) {
      lo = 0; hi = 0; target = 0;
    } else if (durationMin < 45) {
      lo = 0; hi = 30; target = 0;
    } else if (durationMin < 75) {
      lo = 30; hi = 45; target = 30;
    } else if (durationMin < 120) {
      lo = 40; hi = 60; target = 45;
    } else if (durationMin < 180) {
      lo = 50; hi = 75; target = 60;
    } else {
      lo = 60; hi = 90; target = 60;
    }
    return { lo: lo, hi: hi, target: target };
  }

  var TEMP_STEPS = [
    { max: 5, factor: 0.80, label: '한겨울(5℃ 이하)' },
    { max: 12, factor: 0.90, label: '쌀쌀함(5~12℃)' },
    { max: 18, factor: 1.00, label: '선선함(12~18℃)' },
    { max: 23, factor: 1.10, label: '따뜻함(18~23℃)' },
    { max: 28, factor: 1.20, label: '더움(23~28℃)' },
    { max: 99, factor: 1.30, label: '무더위(28℃ 이상)' }
  ];

  function tempFactor(tempC) {
    for (var i = 0; i < TEMP_STEPS.length; i++) {
      if (tempC <= TEMP_STEPS[i].max) return TEMP_STEPS[i];
    }
    return TEMP_STEPS[TEMP_STEPS.length - 1];
  }

  // 시간당 수분 섭취량(ml) - 체중 기반 추정 + 기온 보정
  function fluidTargets(weightKg, tempC) {
    var w = isNum(weightKg) && weightKg > 0 ? weightKg : 65;
    var step = tempFactor(isNum(tempC) ? tempC : 18);
    var base = w * 7 * step.factor;
    var mid = clamp(Math.round(base / 50) * 50, 300, 1200);
    return {
      target: mid,
      lo: clamp(Math.round((mid * 0.75) / 50) * 50, 200, 1400),
      hi: clamp(Math.round((mid * 1.25) / 50) * 50, 250, 1500),
      factor: step.factor,
      factorLabel: step.label
    };
  }

  // 시간당 나트륨(mg) - 수분량 대비 500mg/L 기준
  function sodiumTargets(fluidMlPerHour, tempC) {
    var conc = isNum(tempC) && tempC >= 25 ? 600 : 500;
    var mid = Math.round((fluidMlPerHour * conc) / 1000 / 50) * 50;
    return { target: mid, conc: conc };
  }

  //젤 1개당 탄수화물(g) 기본값
  var DEFAULT_GEL_CARBS = 25;

  function buildFuelPlan(opts) {
    var distanceKm = opts.distanceKm;
    var totalSec = opts.totalSec;
    var weightKg = opts.weightKg;
    var tempC = opts.tempC;
    var gelCarbs = opts.gelCarbs || DEFAULT_GEL_CARBS;
    var durationMin = totalSec / 60;
    var carb = carbTargets(durationMin);
    var totalCarbs = Math.round((carb.target * durationMin) / 60);
    var gelCount = gelCarbs > 0 ? Math.max(0, Math.round(totalCarbs / gelCarbs)) : 0;
    var fluid = fluidTargets(weightKg, tempC);
    var fluidTotal = Math.round((fluid.target * durationMin) / 60);
    var sodium = sodiumTargets(fluid.target, tempC);
    var sodiumTotal = Math.round((sodium.target * durationMin) / 60);
    var paceMinPerKm = distanceKm > 0 ? durationMin / distanceKm : 0;

    // 젤 섭취 시점(분)과 km
    var gels = [];
    if (gelCount > 0 && durationMin > 20) {
      var start = durationMin <= 60 ? Math.round(durationMin * 0.4) : 25;
      var end = Math.max(start + 5, Math.round(durationMin - 15));
      var interval = gelCount > 1 ? (end - start) / (gelCount - 1) : 0;
      for (var i = 0; i < gelCount; i++) {
        var tmin = gelCount > 1 ? start + interval * i : start;
        gels.push({
          minute: tmin,
          km: paceMinPerKm > 0 ? tmin / paceMinPerKm : 0,
          index: i + 1
        });
      }
    }

    // 물 · 스포츠음료 지점: 5km 단위 (마지막 5km 지점 제외)
    var waters = [];
    var perStop = paceMinPerKm > 0 ? (fluid.target * paceMinPerKm * 5) / 60 : 120;
    perStop = Math.max(60, Math.round(perStop / 10) * 10);
    for (var km = 5; km < distanceKm - 1; km += 5) {
      waters.push({
        km: km,
        minute: paceMinPerKm * km,
        ml: perStop
      });
    }

    var events = [];
    gels.forEach(function (g) {
      events.push({
        km: g.km,
        minute: g.minute,
        type: 'gel',
        title: '에너지젤 ' + g.index + '개',
        desc: '탄수화물 약 ' + gelCarbs + 'g · 물 150~200ml와 함께'
      });
    });
    waters.forEach(function (w) {
      events.push({
        km: w.km,
        minute: w.minute,
        type: 'water',
        title: '수분 보급',
        desc: '물 또는 스포츠음료 ' + (w.ml > 0 ? w.ml : 120) + 'ml'
      });
    });

    events.sort(function (a, b) { return a.km - b.km; });

    // 가까운 지점(0.4km 이내)은 한 줄로 합치기
    var merged = [];
    events.forEach(function (ev) {
      var last = merged[merged.length - 1];
      if (last && Math.abs(last.km - ev.km) < 0.4) {
        last.items.push(ev);
        last.type = last.type === 'gel' || ev.type === 'gel' ? 'gel' : last.type;
        last.minute = Math.min(last.minute, ev.minute);
      } else {
        merged.push({
          km: ev.km,
          minute: ev.minute,
          type: ev.type,
          items: [ev]
        });
      }
    });

    var timeline = merged.map(function (m) {
      return {
        km: m.km,
        minute: m.minute,
        type: m.type,
        title: m.items.map(function (it) { return it.title; }).join(' + '),
        desc: m.items.map(function (it) { return it.desc; }).join(' / ')
      };
    });

    return {
      durationMin: durationMin,
      distanceKm: distanceKm,
      paceSecPerKm: paceMinPerKm * 60,
      carb: carb,
      totalCarbs: totalCarbs,
      gelCarbs: gelCarbs,
      gelCount: gelCount,
      gels: gels,
      fluid: fluid,
      fluidTotal: fluidTotal,
      sodium: sodium,
      sodiumTotal: sodiumTotal,
      timeline: timeline,
      carbPerHourActual: durationMin > 0 ? Math.round((gelCount * gelCarbs) / (durationMin / 60)) : 0
    };
  }

  /* ---------------- 스플릿 전략 ---------------- */

  // pct: -3(네거티브 3%) ~ +3(포지티브 3%), 0 = 이븐
  function buildSplitPlan(distanceKm, totalSec, pct, unitKm) {
    var unit = unitKm || 5;
    if (!isNum(distanceKm) || distanceKm <= 0 || !isNum(totalSec) || totalSec <= 0) {
      return { rows: [], basePace: 0, firstPace: 0, secondPace: 0 };
    }
    var base = totalSec / distanceKm;
    var k = (isNum(pct) ? pct : 0) / 100;
    k = clamp(k, -0.08, 0.08);
    var firstPace = base * (1 - k);
    var secondPace = base * (1 + k);
    var half = distanceKm / 2;

    function cumAt(km) {
      if (km <= 0) return 0;
      if (km <= half) return km * firstPace;
      return half * firstPace + (km - half) * secondPace;
    }

    var marks = [];
    for (var m = unit; m < distanceKm - 0.01; m += unit) {
      marks.push(m);
    }
    marks.push(distanceKm);

    var rows = [];
    var prevKm = 0;
    var prevCum = 0;
    marks.forEach(function (km) {
      var cum = cumAt(km);
      var segSec = cum - prevCum;
      var segKm = km - prevKm;
      rows.push({
        fromKm: prevKm,
        toKm: km,
        label: formatKmLabel(prevKm) + '–' + formatKmLabel(km),
        segSec: segSec,
        segKm: segKm,
        segPace: segKm > 0 ? segSec / segKm : 0,
        cumSec: cum,
        cumPace: km > 0 ? cum / km : 0,
        isFinal: Math.abs(km - distanceKm) < 0.001,
        partial: segKm < unit - 0.001
      });
      prevKm = km;
      prevCum = cum;
    });

    return {
      basePace: base,
      firstPace: firstPace,
      secondPace: secondPace,
      halfSec: cumAt(half),
      rows: rows,
      totalSec: cumAt(distanceKm),
      pct: pct
    };
  }

  function formatKmLabel(km) {
    if (Math.abs(km - Math.round(km)) < 0.0001) return String(Math.round(km)) + 'K';
    var rounded = Math.round(km * 10) / 10;
    return (Math.abs(rounded - 21.1) < 0.01 ? '21.1K' : rounded + 'K');
  }

  /* ---------------- 심박수 존 (HR Zone) ---------------- */

  // Tanaka 등(2001)의 나이 기반 최대심박수 추정식. 220−나이보다 오차가 작습니다.
  function hrMaxFromAge(age) {
    if (!isNum(age) || age <= 0) return 0;
    return 208 - 0.7 * age;
  }

  // 여유심박수(HRR) = 최대심박수 − 안정시심박수
  function hrReserve(hrMax, rhr) {
    if (!isNum(hrMax) || !isNum(rhr) || hrMax <= rhr) return 0;
    return hrMax - rhr;
  }

  var HR_ZONE_DEFS = [
    {
      key: 1, name: 'Zone 1 · 회복', en: 'Recovery', lo: 50, hi: 60,
      purpose: '회복주·워밍업·쿨다운', guide: '대화가 편안하고 코로 숨쉴 수 있는 강도. 피로를 풀면서 혈류를 돕습니다.'
    },
    {
      key: 2, name: 'Zone 2 · 유산소', en: 'Aerobic', lo: 60, hi: 70,
      purpose: '기초 지구력·지방 대사', guide: '대화가 가능한 가장 빠른 강도. 주간 볼륨의 대부분을 여기에 두는 것이 좋습니다.'
    },
    {
      key: 3, name: 'Zone 3 · 템포', en: 'Tempo', lo: 70, hi: 80,
      purpose: '지구력·페이스 감각', guide: '짧은 문장은 말할 수 있지만 대화는 어려운 강도. 마라톤 페이스 훈련에 씁니다.'
    },
    {
      key: 4, name: 'Zone 4 · 역치', en: 'Threshold', lo: 80, hi: 90,
      purpose: '젖산 역치 향상', guide: '20~40분 유지 가능한 “편안하게 힘든” 강도. 템포런·크루즈 인터벌에 씁니다.'
    },
    {
      key: 5, name: 'Zone 5 · 최대', en: 'VO2max', lo: 90, hi: 100,
      purpose: '최대산소섭취량·스피드', guide: '3~5분만 유지 가능한 강도. 인터벌 반복으로 짧게 자극합니다.'
    }
  ];

  // Karvonen(HRR) 방식과 %HRmax 방식을 함께 계산해 돌려줍니다.
  function hrZones(opts) {
    opts = opts || {};
    var hrMax = opts.hrMax;
    var rhr = isNum(opts.rhr) ? clamp(opts.rhr, 30, 120) : 0;
    var zones = [];
    if (!isNum(hrMax) || hrMax <= 0) return zones;
    var hrr = hrReserve(hrMax, rhr);

    HR_ZONE_DEFS.forEach(function (z) {
      var maxLo = (hrMax * z.lo) / 100;
      var maxHi = (hrMax * z.hi) / 100;
      var karvLo = hrr > 0 ? rhr + (hrr * z.lo) / 100 : maxLo;
      var karvHi = hrr > 0 ? rhr + (hrr * z.hi) / 100 : maxHi;
      zones.push({
        key: z.key,
        name: z.name,
        en: z.en,
        pctLo: z.lo,
        pctHi: z.hi,
        pctLabel: z.lo + '~' + z.hi + '%',
        purpose: z.purpose,
        guide: z.guide,
        karvLo: karvLo,
        karvHi: karvHi,
        maxLo: maxLo,
        maxHi: maxHi
      });
    });
    return zones;
  }

  /* ---------------- 러닝화 수명 ---------------- */

  var SHOE_BASE_KM = { daily: 700, cushion: 800, carbon: 350 };

  var SHOE_TYPES = {
    daily: { label: '데일리 트레이너', baseKm: 700, note: '일상 훈련의 주력화. EVA·복합 폼이 많아 수명이 가장 깁니다.' },
    cushion: { label: '쿠션화 (맥스 쿠션)', baseKm: 800, note: '두꺼운 폼으로 충격 흡수가 좋아 장거리 훈련에 유리합니다.' },
    carbon: { label: '카본 레이싱화', baseKm: 350, note: 'PEBA 폼과 카본 플레이트는 가볍지만 폼이 빨리 눌립니다.' }
  };

  var SHOE_WEIGHTS = [
    { max: 60, factor: 1.1, label: '60kg 미만' },
    { max: 75, factor: 1.0, label: '60~75kg' },
    { max: 90, factor: 0.9, label: '75~90kg' },
    { max: 999, factor: 0.8, label: '90kg 이상' }
  ];

  var SHOE_SURFACES = {
    asphalt: { factor: 1.0, label: '아스팔트·도로' },
    track: { factor: 1.05, label: '트랙·우레탄' },
    trail: { factor: 0.9, label: '트레일·비포장' }
  };

  function shoeWeightFactor(weightKg) {
    if (!isNum(weightKg) || weightKg <= 0) return 1.0;
    for (var i = 0; i < SHOE_WEIGHTS.length; i++) {
      if (weightKg < SHOE_WEIGHTS[i].max) return SHOE_WEIGHTS[i].factor;
    }
    return 0.8;
  }

  function shoeLife(opts) {
    opts = opts || {};
    var type = SHOE_TYPES[opts.type] ? opts.type : 'daily';
    var surface = SHOE_SURFACES[opts.surface] ? opts.surface : 'asphalt';
    var weekly = isNum(opts.weeklyKm) && opts.weeklyKm > 0 ? opts.weeklyKm : 0;
    var current = isNum(opts.currentKm) && opts.currentKm > 0 ? opts.currentKm : 0;
    var base = SHOE_TYPES[type].baseKm;
    var wf = shoeWeightFactor(opts.weightKg);
    var sf = SHOE_SURFACES[surface].factor;
    var total = Math.round((base * wf * sf) / 10) * 10;
    var remaining = Math.max(0, total - current);
    var weeks = weekly > 0 ? remaining / weekly : 0;
    var months = (weeks * 7) / 30.4375;
    var pctUsed = total > 0 ? clamp((current / total) * 100, 0, 100) : 0;
    return {
      type: type,
      typeLabel: SHOE_TYPES[type].label,
      surface: surface,
      surfaceLabel: SHOE_SURFACES[surface].label,
      baseKm: base,
      weightFactor: wf,
      surfaceFactor: sf,
      totalKm: total,
      remainingKm: remaining,
      weeks: weeks,
      months: months,
      pctUsed: pctUsed,
      weeklyKm: weekly,
      currentKm: current,
      replaceBy: current >= total
    };
  }

  /* ---------------- 케이던스 · 보폭 · 페이스 ---------------- */

  // 케이던스(spm)와 페이스(초/km) → 1보당 보폭(cm)
  function strideCmFromCadence(spm, paceSecPerKm) {
    if (!isNum(spm) || spm <= 0 || !isNum(paceSecPerKm) || paceSecPerKm <= 0) return 0;
    return ((60000 / paceSecPerKm) / spm) * 100;
  }

  // 케이던스(spm)와 보폭(cm) → 페이스(초/km)
  function paceFromCadenceStride(spm, strideCm) {
    if (!isNum(spm) || spm <= 0 || !isNum(strideCm) || strideCm <= 0) return 0;
    var metersPerMin = (spm * strideCm) / 100;
    if (metersPerMin <= 0) return 0;
    return 60000 / metersPerMin;
  }

  function cadenceSummary(opts) {
    opts = opts || {};
    var spm = isNum(opts.spm) ? opts.spm : 0;
    var strideCm = isNum(opts.strideCm) ? opts.strideCm : 0;
    var paceSec = isNum(opts.paceSecPerKm) ? opts.paceSecPerKm : 0;
    if (strideCm <= 0 && paceSec > 0) strideCm = strideCmFromCadence(spm, paceSec);
    if (paceSec <= 0 && strideCm > 0) paceSec = paceFromCadenceStride(spm, strideCm);
    var speedKmh = paceSec > 0 ? 3600 / paceSec : 0;
    var heightCm = isNum(opts.heightCm) ? opts.heightCm : 0;
    var ratio = heightCm > 0 && strideCm > 0 ? (strideCm / heightCm) * 100 : 0;
    return {
      spm: spm,
      strideCm: strideCm,
      paceSec: paceSec,
      speedKmh: speedKmh,
      heightCm: heightCm,
      ratio: ratio,
      times: [
        { key: '10k', label: '10K', seconds: paceSec * 10 },
        { key: 'half', label: '하프', seconds: paceSec * 21.0975 },
        { key: 'full', label: '풀코스', seconds: paceSec * 42.195 }
      ]
    };
  }

  /* ---------------- 트레드밀 경사 → 야외 페이스 환산 ---------------- */

  // 미국스포츠의학회(ACSM) 러닝 대사 방정식
  //   VO2(ml/kg/min) = 0.2·v + 0.9·v·grade + 3.5
  // v 는 분당 이동 거리(m/min), grade 는 경사도 소수(5% → 0.05).
  // 야외 평지 = 경사 1% 트레드밀로 환산한다(공기 저항 보정).
  var OUTDOOR_EQ_GRADE = 1; // Jones & Doust 1996: 경사 1% ≈ 야외 평지
  var TREADMILL_GRADES = [0, 1, 2, 3, 4, 5, 7, 10];
  var TREADMILL_TIMES = [
    { key: '5k', label: '5K', km: 5 },
    { key: '10k', label: '10K', km: 10 },
    { key: 'half', label: '하프 (21.0975km)', km: 21.0975 },
    { key: 'full', label: '풀코스 (42.195km)', km: 42.195 }
  ];

  function treadmillVo2(speedKmh, inclinePct) {
    if (!isNum(speedKmh) || speedKmh <= 0) return 0;
    var v = (speedKmh * 1000) / 60;
    var grade = (isNum(inclinePct) ? inclinePct : 0) / 100;
    return 0.2 * v + 0.9 * v * grade + 3.5;
  }

  // 같은 VO2 를 내는 속도(km/h). 경사도가 있으면 속도가 그만큼 낮아진다.
  function treadmillSpeedForVo2(vo2, inclinePct) {
    var grade = (isNum(inclinePct) ? inclinePct : 0) / 100;
    var denom = 0.2 + 0.9 * grade;
    if (!isNum(vo2) || vo2 <= 3.5 || denom <= 0) return 0;
    return ((vo2 - 3.5) / denom) * 60 / 1000;
  }

  function treadmillSummary(opts) {
    opts = opts || {};
    var mode = opts.mode === 'outdoor' ? 'outdoor' : 'tread';
    var inclinePct = clamp(isNum(opts.inclinePct) ? opts.inclinePct : 0, 0, 15);
    var speedKmh = 0;
    var eqPaceSec = 0;
    var vo2 = 0;

    if (mode === 'tread') {
      speedKmh = isNum(opts.speedKmh) ? opts.speedKmh : 0;
      if (speedKmh <= 0) return emptyTreadmillSummary(mode, inclinePct);
      vo2 = treadmillVo2(speedKmh, inclinePct);
      var flatSpeed = treadmillSpeedForVo2(vo2, OUTDOOR_EQ_GRADE);
      eqPaceSec = flatSpeed > 0 ? 3600 / flatSpeed : 0;
    } else {
      var targetPace = isNum(opts.paceSecPerKm) ? opts.paceSecPerKm : 0;
      if (targetPace <= 0) return emptyTreadmillSummary(mode, inclinePct);
      vo2 = treadmillVo2(3600 / targetPace, OUTDOOR_EQ_GRADE);
      speedKmh = treadmillSpeedForVo2(vo2, inclinePct);
      eqPaceSec = targetPace;
    }

    var paceSec = speedKmh > 0 ? 3600 / speedKmh : 0;
    var eqSpeedKmh = eqPaceSec > 0 ? 3600 / eqPaceSec : 0;
    var v = (speedKmh * 1000) / 60;
    var flatVo2 = 0.2 * v + 3.5;
    var loadPct = flatVo2 > 0 ? ((0.9 * v * (inclinePct / 100)) / flatVo2) * 100 : 0;

    var grades = TREADMILL_GRADES.map(function (g) {
      if (mode === 'tread') {
        var gradedVo2 = treadmillVo2(speedKmh, g);
        var gradedSpeed = treadmillSpeedForVo2(gradedVo2, OUTDOOR_EQ_GRADE);
        return {
          grade: g,
          speedKmh: speedKmh,
          paceSec: paceSec,
          eqSpeedKmh: gradedSpeed,
          eqPaceSec: gradedSpeed > 0 ? 3600 / gradedSpeed : 0,
          vo2: gradedVo2
        };
      }
      var speedAtGrade = treadmillSpeedForVo2(vo2, g);
      return {
        grade: g,
        speedKmh: speedAtGrade,
        paceSec: speedAtGrade > 0 ? 3600 / speedAtGrade : 0,
        eqSpeedKmh: eqSpeedKmh,
        eqPaceSec: eqPaceSec,
        vo2: vo2
      };
    });

    return {
      mode: mode,
      inclinePct: inclinePct,
      speedKmh: speedKmh,
      paceSec: paceSec,
      eqSpeedKmh: eqSpeedKmh,
      eqPaceSec: eqPaceSec,
      vo2: vo2,
      loadPct: loadPct,
      grades: grades,
      times: TREADMILL_TIMES.map(function (t) {
        return {
          key: t.key,
          label: t.label,
          km: t.km,
          treadSec: paceSec * t.km,
          eqSec: eqPaceSec * t.km
        };
      })
    };
  }

  function emptyTreadmillSummary(mode, inclinePct) {
    return {
      mode: mode,
      inclinePct: inclinePct,
      speedKmh: 0,
      paceSec: 0,
      eqSpeedKmh: 0,
      eqPaceSec: 0,
      vo2: 0,
      loadPct: 0,
      grades: TREADMILL_GRADES.map(function (g) {
        return { grade: g, speedKmh: 0, paceSec: 0, eqSpeedKmh: 0, eqPaceSec: 0, vo2: 0 };
      }),
      times: TREADMILL_TIMES.map(function (t) {
        return { key: t.key, label: t.label, km: t.km, treadSec: 0, eqSec: 0 };
      })
    };
  }

  /* ---------------- 기온 · 습도 페이스 보정 ---------------- */

  // Magnus 공식 기반 이슬점(℃)
  function dewPoint(tempC, rh) {
    if (!isNum(tempC) || !isNum(rh) || rh <= 0) return 0;
    var r = clamp(rh, 1, 100);
    var a = 17.27;
    var b = 237.7;
    var alpha = (a * tempC) / (b + tempC) + Math.log(r / 100);
    return (b * alpha) / (a - alpha);
  }

  // 미국 기상청(NWS) 열지수 근사 (℃). 26.7℃ 미만이면 기온을 그대로 돌려줍니다.
  function heatIndex(tempC, rh) {
    if (!isNum(tempC) || !isNum(rh)) return 0;
    if (tempC < 26.7) return tempC;
    var t = tempC * 9 / 5 + 32;
    var r = clamp(rh, 1, 100);
    var hi = -42.379 + 2.04901523 * t + 10.14333127 * r - 0.22475541 * t * r
      - 0.00683783 * t * t - 0.05481717 * r * r + 0.00122874 * t * t * r
      + 0.00085282 * t * r * r - 0.00000199 * t * t * r * r;
    return ((hi - 32) * 5) / 9;
  }

  // 이슬점·기온으로 추정한 페이스 저하율(%). 쾌적 기준은 10~15℃.
  function heatPenalty(tempC, rh) {
    var t = isNum(tempC) ? tempC : 15;
    var r = isNum(rh) ? clamp(rh, 1, 100) : 50;
    var dew = dewPoint(t, r);
    var tempPen = t > 15 ? (t - 15) * 0.4 : 0;
    var dewPen = 0;
    if (dew > 26) dewPen = 8;
    else if (dew > 24) dewPen = 7;
    else if (dew > 21) dewPen = 5;
    else if (dew > 18) dewPen = 3.5;
    else if (dew > 15) dewPen = 2;
    else if (dew > 10) dewPen = 1;
    var coldPen = t < 0 ? Math.min(2, -t * 0.2) : 0;
    var pct = Math.min(12, Math.max(tempPen, dewPen, coldPen));

    var level = '쾌적';
    var advice = '보정 없이 평소 페이스로 달려도 좋습니다.';
    if (t < 0) {
      level = '한파';
      advice = '충분히 몸을 데우고, 첫 1~2km는 평소보다 천천히 출발하세요.';
    } else if (pct >= 6) {
      level = '매우 위험';
      advice = '페이스를 크게 낮추고, 15~20분마다 물을 마시세요. 어지러우면 즉시 중단합니다.';
    } else if (pct >= 4) {
      level = '위험';
      advice = '목표 기록보다 완주를 우선하세요. 그늘·수분 지점을 미리 확인합니다.';
    } else if (pct >= 2) {
      level = '주의';
      advice = '페이스를 2~4% 낮추고 수분을 조금 더 챙기세요.';
    } else if (pct > 0) {
      level = '약간 더움';
      advice = '호흡과 심박수를 보며 무리하지 않는 선에서 조절하세요.';
    }

    return {
      pct: pct,
      dewPoint: dew,
      heatIndex: heatIndex(t, r),
      tempPenalty: tempPen,
      dewPenalty: dewPen,
      coldPenalty: coldPen,
      level: level,
      advice: advice
    };
  }

  function weatherPace(basePaceSec, tempC, rh) {
    var adj = heatPenalty(tempC, rh);
    var base = isNum(basePaceSec) && basePaceSec > 0 ? basePaceSec : 0;
    var adjusted = base * (1 + adj.pct / 100);
    return {
      basePace: base,
      adjustedPace: adjusted,
      penaltyPct: adj.pct,
      dewPoint: adj.dewPoint,
      heatIndex: adj.heatIndex,
      level: adj.level,
      advice: adj.advice,
      times: [
        { key: '10k', label: '10K', base: base * 10, adjusted: adjusted * 10 },
        { key: 'half', label: '하프', base: base * 21.0975, adjusted: adjusted * 21.0975 },
        { key: 'full', label: '풀코스', base: base * 42.195, adjusted: adjusted * 42.195 }
      ]
    };
  }

  /* ---------------- 테이퍼링 · 10% 증량 ---------------- */

  // 대회까지 남은 주수에 따른 주차별 볼륨 비율
  function taperRatios(weeksToRace) {
    if (!isNum(weeksToRace)) return [];
    if (weeksToRace >= 3) return [0.75, 0.5, 0.3];
    if (weeksToRace === 2) return [0.65, 0.35];
    if (weeksToRace === 1) return [0.3];
    return [];
  }

  function taperPlan(peakKm, weeksToRace) {
    var ratios = taperRatios(weeksToRace);
    if (!isNum(peakKm) || peakKm <= 0) return [];
    return ratios.map(function (r, i) {
      return {
        weeksBefore: ratios.length - i,
        pct: Math.round(r * 100),
        km: Math.round(peakKm * r * 10) / 10
      };
    });
  }

  // 10% 룰: 현재 주간 거리에서 매주 10%씩 늘린 계획(4주 기본)
  function buildProgression(currentKm, weeks, pct) {
    var w = isNum(weeks) && weeks > 0 ? Math.floor(weeks) : 4;
    var p = isNum(pct) ? pct : 10;
    if (!isNum(currentKm) || currentKm <= 0) return [];
    var rows = [];
    for (var i = 1; i <= w; i++) {
      var km = currentKm * Math.pow(1 + p / 100, i);
      rows.push({
        week: i,
        km: Math.round(km * 2) / 2,
        longRunKm: Math.round(km * 0.32 * 2) / 2
      });
    }
    return rows;
  }

  // 두 날짜(YYYY-MM-DD) 사이 일수. today 를 생략하면 오늘.
  function daysBetween(dateStr, todayStr) {
    var a = new Date(dateStr + 'T00:00:00');
    var b = todayStr ? new Date(todayStr + 'T00:00:00') : new Date();
    if (isNaN(a.getTime()) || isNaN(b.getTime())) return 0;
    return Math.round((a.getTime() - b.getTime()) / 86400000);
  }

  function weeksUntilRace(dateStr, todayStr) {
    var days = daysBetween(dateStr, todayStr);
    if (days < 0) return 0;
    return Math.ceil(days / 7);
  }

  /* ---------------- 국내 주요 마라톤 대회 프리셋 (2027) ---------------- */

  // 2026-12-07 기준 각 대회 공식 홈페이지·주최 측 공고로 확인한 값입니다.
  // status: 'confirmed' = 2027년 대회일 공식 확정 / 'expected' = 예년 일정 기준 예상(미확정)
  // dists: 이 계산기가 다룰 수 있는 종목 키(DISTANCES 기준)
  var RACES = [
    {
      id: 'daegu', name: '대구마라톤', full: '2027 대구마라톤',
      date: '2027-02-28', status: 'confirmed', region: '대구',
      dists: ['full', '10k', '5k'], defaultDist: 'full',
      source: 'daegumarathon.daegu.go.kr',
      note: '국채보상공원 출발·도착 · 국내 유일 골드 라벨'
    },
    {
      id: 'suwon', name: '경기수원국제하프마라톤', full: '2027 경기수원국제하프마라톤',
      date: '2027-02-28', status: 'confirmed', region: '수원',
      dists: ['half', '10k', '5k'], defaultDist: 'half',
      source: 'ggimarathon.com',
      note: '수원종합운동장 출발·도착 · 하프 중심'
    },
    {
      id: 'seoul', name: '서울마라톤', full: '2027 서울마라톤 겸 제97회 동아마라톤',
      date: '2027-03-21', status: 'confirmed', region: '서울',
      dists: ['full', '10k'], defaultDist: 'full',
      source: 'seoul-marathon.com',
      note: '광화문광장 출발 · 풀 5시간 제한 · 하프 종목 없음'
    },
    {
      id: 'taehwa', name: '태화강국제마라톤', full: '제24회 태화강국제마라톤',
      date: '2027-03-27', status: 'confirmed', region: '울산',
      dists: ['full', 'half', '10k', '5k'], defaultDist: 'full',
      source: 'ulsanmaeilmara.com',
      note: '태화강국가정원 · 토요일 대회'
    },
    {
      id: 'hapcheon', name: '합천벚꽃마라톤', full: '제26회 합천벚꽃마라톤',
      date: '2027-03-28', status: 'confirmed', region: '합천',
      dists: ['full', 'half', '10k', '5k'], defaultDist: 'full',
      source: 'hcmrt.or.kr',
      note: '합천공설운동장 · 벚꽃 코스'
    },
    {
      id: 'yeongju', name: '영주소백산마라톤', full: '2027 영주소백산마라톤',
      date: '2027-04-04', status: 'confirmed', region: '영주',
      dists: ['full', 'half', '10k', '5k'], defaultDist: 'full',
      source: 'sobaekmarathon.go.kr',
      note: '영주시민운동장 출발·도착 · 관외 셔틀 운영'
    },
    {
      id: 'incheon', name: '인천 K-마라톤', full: '2027 인천 K-마라톤',
      date: '2027-04-11', status: 'confirmed', region: '인천',
      dists: ['full', '10k', '5k'], defaultDist: 'full',
      source: 'k-player.or.kr/incheon2027',
      note: '아시아드주경기장 · 하프 기록으로 풀코스 신청'
    },
    {
      id: 'seoulhalf', name: '서울하프마라톤', full: '2027 서울하프마라톤',
      date: '2027-04-25', status: 'expected', region: '서울',
      dists: ['half', '10k'], defaultDist: 'half',
      source: 'seoulhalfmarathon.com',
      note: '4월 마지막 일요일 · 2026년 대회(4/26) 기준 예상'
    },
    {
      id: 'chuncheon', name: '춘천마라톤', full: '2027 춘천마라톤',
      date: '2027-10-31', status: 'expected', region: '춘천',
      dists: ['full', '10k'], defaultDist: 'full',
      source: 'chuncheonmarathon.com',
      note: '10월 마지막 일요일 · 2026년 대회(10/25) 기준 예상'
    },
    {
      id: 'jtbc', name: 'JTBC 서울마라톤', full: '2027 JTBC 서울마라톤',
      date: '2027-11-07', status: 'expected', region: '서울',
      dists: ['full', '10k'], defaultDist: 'full',
      source: 'marathon.jtbc.com',
      note: '11월 첫 일요일 · 2026년 대회(11/1) 기준 예상'
    }
  ];

  function raceById(id) {
    if (!id) return null;
    for (var i = 0; i < RACES.length; i++) {
      if (RACES[i].id === id) return RACES[i];
    }
    return null;
  }

  // 통계용 대회 id: 프리셋 id 만 허용하고, 직접 입력한 대회(대회명은 사용자 입력)는 'custom'.
  function raceIdForTrack(id) {
    return raceById(id) ? id : 'custom';
  }

  // 'YYYY-MM-DD' → 그 날 0시의 Date (해석할 수 없으면 null)
  function parseDayStr(dateStr) {
    if (!dateStr) return null;
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(dateStr));
    if (!m) return null;
    var y = Number(m[1]);
    var mo = Number(m[2]);
    var da = Number(m[3]);
    var d = new Date(y, mo - 1, da);
    if (isNaN(d.getTime())) return null;
    // 2027-02-30 처럼 넘치는 날짜는 Date 가 다음 달로 넘기므로 되돌려 확인한다.
    if (d.getFullYear() !== y || d.getMonth() !== mo - 1 || d.getDate() !== da) return null;
    return d;
  }

  function dayString(d) {
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
  }

  // 'YYYY-MM-DD' 에 일수를 더한 날짜 문자열
  function addDaysStr(dateStr, days) {
    var d = parseDayStr(dateStr);
    if (!d || !isNum(days)) return '';
    d.setDate(d.getDate() + days);
    return dayString(d);
  }

  var WEEKDAYS_KO = ['일', '월', '화', '수', '목', '금', '토'];

  // '2027-03-21' → '3/21 (일)'
  function formatDateKo(dateStr) {
    var d = parseDayStr(dateStr);
    if (!d) return '';
    return (d.getMonth() + 1) + '/' + d.getDate() + ' (' + WEEKDAYS_KO[d.getDay()] + ')';
  }

  // '2027-03-21' → '2027.3.21 (일)' — 대회 목록처럼 연도가 함께 보여야 하는 곳에 쓴다.
  function formatDateYmdKo(dateStr) {
    var d = parseDayStr(dateStr);
    if (!d) return '';
    return d.getFullYear() + '.' + (d.getMonth() + 1) + '.' + d.getDate() + ' (' + WEEKDAYS_KO[d.getDay()] + ')';
  }

  // '2027-03-21' → '2027년 3월 21일 (일)'
  function formatDateLongKo(dateStr) {
    var d = parseDayStr(dateStr);
    if (!d) return '';
    return d.getFullYear() + '년 ' + (d.getMonth() + 1) + '월 ' + d.getDate() + '일 (' +
      WEEKDAYS_KO[d.getDay()] + ')';
  }

  // 대회일 하나로 D-Day·테이퍼링 시작일·카보로딩 시작일을 계산한다.
  // 테이퍼링은 대회 N주 전 주의 월요일부터, 카보로딩은 대회 3일 전부터 시작한다.
  function raceSchedule(dateStr, todayStr) {
    var raceDay = parseDayStr(dateStr);
    if (!raceDay) return null;
    var today = parseDayStr(todayStr);
    if (!today) {
      var now = new Date();
      today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    }
    var days = Math.round((raceDay.getTime() - today.getTime()) / 86400000);
    var weeks = days > 0 ? Math.ceil(days / 7) : 0;
    var planWeeks = weeks >= 3 ? 3 : weeks;
    var taperStart = planWeeks > 0 ? addDaysStr(dateStr, -((planWeeks - 1) * 7 + 6)) : '';
    var ddayLabel;
    if (days > 0) ddayLabel = 'D-' + days;
    else if (days === 0) ddayLabel = 'D-DAY';
    else ddayLabel = 'D+' + Math.abs(days);
    return {
      days: days,
      weeks: weeks,
      planWeeks: planWeeks,
      ddayLabel: ddayLabel,
      taperStart: taperStart,
      carbStart: addDaysStr(dateStr, -3),
      raceDay: dayString(raceDay),
      passed: days < 0
    };
  }

  /* --------------- 대회 준비물 목록 (체크리스트 · 홈 대시보드 공용) --------------- */

  // 종목·계절별 준비물 목록. 체크리스트 페이지와 홈 D-Day 대시보드가 같은 데이터를 쓴다.
  var GEL_TEXT = {
    '10k': '에너지젤 0~1개 (1시간 이내라면 없어도 됩니다)',
    'half': '에너지젤 3~6개 (완주 1:30~2:30 · 1개당 25g 기준)',
    'full': '에너지젤 7~11개 (완주 3:00~4:30 · 보급 플래너에서 개수 확인)'
  };

  function checklistGroups(dist, season) {
    if (!GEL_TEXT[dist]) dist = 'full';
    var g = [];

    g.push({
      icon: '🎫', title: '대회 필수', items: [
        { id: 'bib', text: '참가번호(배번호) 수령 확인', desc: '모바일 등록증이면 화면 캡처·오프라인 저장' },
        { id: 'id', text: '신분증 또는 등록 확인서', desc: '현장 수령 시 필요할 수 있습니다' },
        { id: 'course', text: '코스 안내도 · 보급소 위치 확인', desc: '화장실, 짐 보관소 위치도 함께' },
        { id: 'transport', text: '교통편 · 주차 · 출발 시간 확인', desc: '대회 당일 통제 구간을 확인하세요' },
        { id: 'emergency', text: '비상 연락처 메모', desc: '휴대폰 잠금 화면에도 표시해 두면 좋습니다' },
        { id: 'cash', text: '현금 · 교통카드', desc: '카드 결제가 안 되는 현장이 있습니다' }
      ]
    });

    g.push({
      icon: '🏃', title: '레이스 장비', items: [
        { id: 'shoes', text: '대회용 러닝화', desc: '최소 2~3회 이상 신어 본 신발' },
        { id: 'socks', text: '대회용 양말', desc: '솔기가 없는 익숙한 양말' },
        { id: 'top', text: '레이스 상의', desc: '땀 배출이 좋은 소재' },
        { id: 'bottom', text: '반바지 또는 타이즈', desc: '마찰이 없는 것을 선택' },
        { id: 'bra', text: '스포츠 브라 (해당 시)', desc: '새것보다 익숙한 것' },
        { id: 'watch', text: 'GPS 워치 · 충전 확인', desc: '전날 밤 100% 충전, 페이스 화면 설정' },
        { id: 'phone', text: '휴대폰 · 충전 · 방수 케이스', desc: '비 오는 날 대비' },
        { id: 'earphones', text: '이어폰 (사용 시)', desc: '대회 규정에 따라 제한될 수 있습니다' },
        { id: 'pacecard', text: '스플릿 표 또는 목표 페이스 메모', desc: '인쇄해서 손목에 차면 가장 확실합니다' },
        { id: 'lube', text: '마찰 방지 크림 · 밴드', desc: '겨드랑이, 사타구니, 젖꼭지' }
      ]
    });

    g.push({
      icon: '🍎', title: '보급 · 영양', items: [
        { id: 'gels', text: GEL_TEXT[dist], desc: '대회에서 먹어 본 제품으로' },
        { id: 'salt', text: '전해질 · 염분 보충제', desc: dist === '10k' ? '더운 날이 아니면 선택' : '땀을 많이 흘리면 필수에 가깝습니다' },
        { id: 'bottle', text: '물병 또는 허리 벨트', desc: dist === '10k' ? '선택 사항' : '보급소 간격이 길면 유용합니다' },
        { id: 'stomach', text: '개인 상비약', desc: '평소 복용하는 약·위장약 (의사와 상담 후)' },
        { id: 'caffeine', text: '카페인 젤 (사용 시)', desc: '후반용으로 1개, 훈련에서 반응 확인' }
      ]
    });

    var seasonItems;
    if (season === 'summer') {
      seasonItems = [
        { id: 's-cap', text: '모자 · 바이저', desc: '챙이 넓은 것이 좋습니다' },
        { id: 's-sun', text: '선크림 · 립밤', desc: '출발 30분 전에 바르세요' },
        { id: 's-cool', text: '쿨링 타월 · 아이스 넥밴드', desc: '목 뒤를 식히면 체감 온도가 내려갑니다' },
        { id: 's-vest', text: '통기성 좋은 민소매 · 반팔', desc: '젖은 옷은 무겁고 쓸립니다' },
        { id: 's-salt', text: '염분 보충제 추가', desc: '땀을 많이 흘리는 날' }
      ];
    } else if (season === 'winter') {
      seasonItems = [
        { id: 'w-gloves', text: '장갑', desc: '손이 얼면 보급도 어려워집니다' },
        { id: 'w-beanie', text: '비니 · 귀마개', desc: '체온의 상당 부분이 머리로 빠져나갑니다' },
        { id: 'w-neck', text: '넥워머', desc: '입과 목을 보호' },
        { id: 'w-jacket', text: '방풍 자켓 또는 긴팔', desc: '출발 직전까지 입고 있다가 벗을 수 있게' },
        { id: 'w-throw', text: '버릴 옷 (오래된 긴팔)', desc: '출발 후 벗어 버리는 용도' },
        { id: 'w-vaseline', text: '바셀린 · 보습제', desc: '건조한 바람으로 인한 갈라짐 방지' },
        { id: 'w-hotpack', text: '핫팩', desc: '대기 시간이 길 때 유용합니다' }
      ];
    } else {
      seasonItems = [
        { id: 'm-wind', text: '바람막이 · 얇은 자켓', desc: '아침과 낮의 기온 차가 큽니다' },
        { id: 'm-arm', text: '팔토시', desc: '더워지면 벗어서 보관' },
        { id: 'm-tee', text: '여분 티셔츠', desc: '출발 전 대기용' },
        { id: 'm-cap', text: '모자 (햇빛이 강한 날)', desc: '가을 오후 대회라면' }
      ];
    }

    g.push({ icon: '🌤️', title: '날씨 대응', items: seasonItems });

    g.push({
      icon: '🧺', title: '도착 후 회복', items: [
        { id: 'r-clothes', text: '여분 옷 (속옷 포함)', desc: '땀에 젖은 옷을 갈아입습니다' },
        { id: 'r-towel', text: '수건', desc: '큰 수건 1장' },
        { id: 'r-sandals', text: '슬리퍼 · 샌들', desc: '발을 쉬게 해 주세요' },
        { id: 'r-blanket', text: '보온 담요 또는 우비', desc: '도착 후 체온 저하 방지' },
        { id: 'r-snack', text: '회복 간식 · 음료', desc: '도착 30분 안에 탄수화물·단백질' },
        { id: 'r-bag', text: '젖은 옷 담을 비닐봉지', desc: '가방이 젖지 않게' },
        { id: 'r-drop', text: '짐 보관 확인', desc: '짐 보관소 위치·번호·마감 시간' }
      ]
    });

    g.push({
      icon: '🌙', title: '대회 전날', items: [
        { id: 'n-pack', text: '짐 싸기 완료', desc: '이 리스트로 가방을 완성하세요' },
        { id: 'n-dinner', text: '탄수화물 위주 저녁 (익숙한 음식)', desc: '과식·술·기름진 음식은 피하기' },
        { id: 'n-water', text: '수분 충분히 섭취', desc: '소변 색이 연한 노란색이면 충분' },
        { id: 'n-sleep', text: '7시간 이상 수면', desc: '잠이 부족해도 이틀 전 숙면이 도움이 됩니다' },
        { id: 'n-alarm', text: '알람 2개 설정', desc: '하나는 침대에서 멀리' }
      ]
    });

    g.push({
      icon: '☀️', title: '당일 아침', items: [
        { id: 'd-breakfast', text: '출발 3시간 전 식사', desc: '평소 먹던 탄수화물 위주로' },
        { id: 'd-toilet', text: '화장실 (출발 전)', desc: '줄이 길 수 있어 여유 있게' },
        { id: 'd-bib', text: '번호표 부착', desc: '가슴 중앙, 핀 4개로 고정' },
        { id: 'd-gps', text: '워치 GPS 잡기', desc: '출발 전에 위성 연결을 확인' },
        { id: 'd-warmup', text: '워밍업 10~15분', desc: '조깅 + 동작 범위 운동' },
        { id: 'd-gel', text: '출발 15~30분 전 젤 (선택)', desc: '풀코스에서 특히 유용' }
      ]
    });

    return g;
  }

  // 대회 날짜 달로 계절을 고른다 (대회 당일 복장 기준).
  function seasonForRaceDate(dateStr) {
    var d = parseDayStr(dateStr);
    if (!d) return 'mild';
    var m = d.getMonth() + 1;
    if (m >= 6 && m <= 8) return 'summer';
    if (m === 12 || m <= 2) return 'winter';
    return 'mild';
  }

  function checklistIds(dist, season) {
    var ids = [];
    checklistGroups(dist, season).forEach(function (g) {
      g.items.forEach(function (it) { ids.push(it.id); });
    });
    return ids;
  }

  /* ---------------- 내 대회 D-Day (홈 고정 대회) ---------------- */

  // 홈·테이퍼링·체크리스트가 함께 쓰는 ‘내 대회’ 저장 키.
  var MY_RACE_KEY = 'dth_my_race_v1';

  function normMyRace(o) {
    if (!o || typeof o !== 'object') return null;
    if (!parseDayStr(o.date)) return null;
    var dist = DISTANCES[o.dist] ? o.dist : 'full';
    var target = null;
    if (isNum(o.targetTime) && o.targetTime > 0) target = Math.round(o.targetTime);
    else if (typeof o.targetTime === 'string') {
      var t = parseTime(o.targetTime);
      if (t > 0) target = Math.round(t);
    }
    var name = typeof o.name === 'string' ? o.name.replace(/\s+/g, ' ').trim() : '';
    if (name.length > 60) name = name.slice(0, 60);
    return {
      id: typeof o.id === 'string' ? o.id : '',
      name: name || '내 대회',
      date: o.date,
      dist: dist,
      status: o.status === 'confirmed' || o.status === 'expected' ? o.status : 'custom',
      targetTime: target,
      updatedAt: typeof o.updatedAt === 'string' ? o.updatedAt : ''
    };
  }

  function readMyRace() {
    try {
      if (typeof localStorage === 'undefined' || !localStorage) return null;
      var raw = localStorage.getItem(MY_RACE_KEY);
      if (!raw) return null;
      return normMyRace(JSON.parse(raw));
    } catch (e) { return null; }
  }

  function saveMyRace(o) {
    var r = normMyRace(o);
    if (!r) return null;
    // 이전에 고정해 둔 대회를 먼저 읽는다(덮어쓰기 전). 같은 대회 재저장은 race_pin 을 보내지 않기 위함.
    var prev = readMyRace();
    try {
      if (typeof localStorage !== 'undefined' && localStorage) {
        localStorage.setItem(MY_RACE_KEY, JSON.stringify(r));
      }
    } catch (e) { /* 저장 불가 시 무시 */ }
    // 2026-12-14 P1-6: 내 대회 저장(핀) 이벤트. 보내는 값은 대회 프리셋 id 하나뿐이다.
    // 새로 고정(!prev)하거나 대회가 바뀐 경우에만 보낸다. 목표 기록·거리만 고쳐 다시 저장할 때는 보내지 않는다.
    var nextId = raceIdForTrack(r.id);
    var prevId = prev ? raceIdForTrack(prev.id) : null;
    try {
      if ((!prev || prevId !== nextId) && typeof window !== 'undefined' && window.hubTrack) {
        window.hubTrack('race_pin', { race_id: nextId });
      }
    } catch (e) { /* 통계 실패는 저장을 막지 않는다 */ }
    return r;
  }

  function clearMyRace() {
    try {
      if (typeof localStorage !== 'undefined' && localStorage) localStorage.removeItem(MY_RACE_KEY);
    } catch (e) { /* 무시 */ }
  }

  // 프리셋 대회 + 종목(+목표 기록)으로 ‘내 대회’ 객체를 만든다.
  function myRaceFromRace(race, dist, targetSec) {
    if (!race || typeof race !== 'object' || !parseDayStr(race.date)) return null;
    return normMyRace({
      id: race.id || '',
      name: race.full || race.name || '',
      date: race.date,
      dist: dist || race.defaultDist || 'full',
      status: race.status,
      targetTime: isNum(targetSec) ? targetSec : null
    });
  }

  function myRaceFromCustom(dateStr, dist, name) {
    return normMyRace({
      id: '', name: name || '직접 입력한 대회', date: dateStr,
      dist: DISTANCES[dist] ? dist : 'full', status: 'custom', targetTime: null
    });
  }

  // 체크리스트 페이지가 마지막으로 그린 목록("rh-checklist-set")을 읽는다.
  function readChecklistSet() {
    try {
      if (typeof localStorage === 'undefined' || !localStorage) return null;
      var raw = localStorage.getItem('rh-checklist-set');
      if (!raw) return null;
      var s = JSON.parse(raw);
      if (!s || !s.ids || !s.ids.length) return null;
      return s;
    } catch (e) { return null; }
  }

  // 브라우저에 저장된 체크 상태("rh-checklist-v1")만 읽는다.
  function readChecklistChecks() {
    try {
      if (typeof localStorage === 'undefined' || !localStorage) return {};
      return JSON.parse(localStorage.getItem('rh-checklist-v1') || '{}') || {};
    } catch (e) { return {}; }
  }

  // 고정한 대회의 준비물 진행률. 체크리스트가 같은 대회를 마지막으로 그렸다면
  // 그 목록(계절을 직접 바꾼 경우 포함)을 그대로 써서 두 화면의 숫자를 맞춘다.
  function checklistProgress(race) {
    if (!race || !parseDayStr(race.date)) return { done: 0, total: 0, pct: 0 };
    var dist = DISTANCES[race.dist] ? race.dist : 'full';
    var ids = null;
    var set = readChecklistSet();
    if (set && set.date === race.date && set.dist === dist && set.ids && set.ids.length) {
      ids = set.ids;
    } else {
      ids = checklistIds(dist, seasonForRaceDate(race.date));
    }
    var checks = readChecklistChecks();
    var done = 0;
    for (var i = 0; i < ids.length; i++) {
      if (checks[ids[i]]) done++;
    }
    return {
      done: done,
      total: ids.length,
      pct: ids.length ? Math.round((done / ids.length) * 100) : 0
    };
  }

  /* ---------------- 결과 카드 이미지 스펙 ---------------- */

  var CARD_FOOTER = '데일리 툴 허브 · collegeedang.github.io';

  // 모든 결과 카드는 같은 모양의 스펙 객체를 씁니다.
  // { tool, headline, unit, sub, metrics[{label,value}], tableTitle, rows[{label,note,value}], footer }
  function paceCardSpec(o) {
    o = o || {};
    if (!isNum(o.pace) || o.pace <= 0) return null;
    var metrics = [
      { label: '마일 페이스', value: formatPace(toMilePace(o.pace)) + ' /mi' },
      { label: '평균 속도', value: toKmh(o.pace).toFixed(1) + ' km/h' }
    ];
    if (isNum(o.vdot) && o.vdot > 0) {
      metrics.push({ label: 'VDOT', value: String(Math.round(o.vdot)) });
    } else {
      metrics.push({ label: '1km 페이스', value: formatPace(o.pace) + ' /km' });
    }
    var rows = (o.rows || []).map(function (r) {
      return { label: r.label, note: formatPace(o.pace), value: formatTime(o.pace * r.km) };
    });
    return {
      tool: '러닝 페이스 계산기',
      headline: o.headline || formatPace(o.pace),
      unit: o.unit === undefined ? '/km' : o.unit,
      sub: o.sub || '',
      metrics: metrics,
      tableTitle: o.rowsTitle || '구간별 통과 시간',
      rows: rows,
      footer: CARD_FOOTER
    };
  }

  function vdotCardSpec(o) {
    o = o || {};
    if (!isNum(o.vdot) || o.vdot <= 0) return null;
    var zones = o.zones && o.zones.length === 5 ? o.zones : zonesForVdot(o.vdot);
    function midPace(z) { return formatPace((z.paceLo + z.paceHi) / 2); }
    var metrics = [
      { label: '이지 (E)', value: midPace(zones[0]) + ' /km' },
      { label: '역치 (T)', value: midPace(zones[2]) + ' /km' },
      { label: '인터벌 (I)', value: midPace(zones[3]) + ' /km' }
    ];
    var rows = zones.map(function (z) {
      return {
        label: z.name,
        note: String(z.pctLabel).replace('100% 속도의 ', '속도 '),
        value: formatPace(z.paceHi) + '~' + formatPace(z.paceLo) + ' /km'
      };
    });
    return {
      tool: 'VDOT 훈련 존 계산기',
      headline: String(Math.round(o.vdot)),
      unit: 'VDOT',
      sub: o.sub || '',
      metrics: metrics,
      tableTitle: '훈련 존 5구간 페이스',
      rows: rows,
      footer: CARD_FOOTER
    };
  }

  function splitCardSpec(o) {
    o = o || {};
    var plan = o.plan;
    if (!plan || !plan.rows || !plan.rows.length) return null;
    var metrics = [
      { label: '전반 페이스', value: formatPace(plan.firstPace) + ' /km' },
      { label: '후반 페이스', value: formatPace(plan.secondPace) + ' /km' },
      { label: o.halfLabel || '하프 21.1K 통과', value: formatTime(isNum(o.halfSec) ? o.halfSec : plan.halfSec) }
    ];
    var rows = plan.rows.map(function (r) {
      return {
        label: r.label,
        note: formatPace(r.segPace),
        value: formatTime(r.cumSec)
      };
    });
    return {
      tool: '스플릿 전략표',
      headline: formatTime(plan.totalSec),
      unit: '',
      sub: o.sub || '',
      metrics: metrics,
      tableTitle: '5km 구간 페이스 · 누적 시간',
      rows: rows,
      footer: CARD_FOOTER
    };
  }

  /* ---------------- 도구 간 연결 (URL 쿼리 파라미터) ---------------- */

  // "?dist=10k&time=3000" → { dist: '10k', time: '3000' }
  // URLSearchParams 를 먼저 쓰고, 없는 환경(구형 브라우저·테스트)에서는 직접 나눕니다.
  function readQuery(search) {
    var out = {};
    if (!search) return out;
    var q = String(search);
    if (q.charAt(0) === '?') q = q.slice(1);
    if (!q) return out;
    if (typeof URLSearchParams !== 'undefined') {
      try {
        var sp = new URLSearchParams(q);
        var found = false;
        sp.forEach(function (v, k) { out[k] = v; found = true; });
        if (found) return out;
      } catch (e) { out = {}; }
    }
    q.split('&').forEach(function (pair) {
      if (!pair) return;
      var i = pair.indexOf('=');
      out[decodePart(i < 0 ? pair : pair.slice(0, i))] = decodePart(i < 0 ? '' : pair.slice(i + 1));
    });
    return out;
  }

  function decodePart(s) {
    try { return decodeURIComponent(String(s).replace(/\+/g, ' ')); } catch (e) { return String(s); }
  }

  // { dist: '10k', time: 3000 } → "?dist=10k&time=3000" (빈 값은 생략)
  function buildQuery(params) {
    var parts = [];
    var obj = params || {};
    Object.keys(obj).forEach(function (k) {
      var v = obj[k];
      if (v === null || v === undefined || v === '') return;
      parts.push(encodeURIComponent(k) + '=' + encodeURIComponent(String(v)));
    });
    return parts.length ? '?' + parts.join('&') : '';
  }

  // 기록 파라미터: "3000"(초), "50:00", "1:45:00" → 초. 해석할 수 없으면 null
  function parseSecondsParam(v) {
    if (v === null || v === undefined || v === '') return null;
    var str = String(v).trim().replace(',', '.');
    var sec = str.indexOf(':') >= 0 ? parseTime(str) : parseFloat(str);
    if (!isNum(sec) || sec <= 0 || sec > 86400) return null;
    return sec;
  }

  // 페이스 파라미터: "300"(초/km), "5:00" → 초/km. 해석할 수 없으면 null
  function parsePaceParam(v) {
    var sec = parseSecondsParam(v);
    if (sec === null || sec < 60 || sec > 3600) return null;
    return sec;
  }

  // 거리 파라미터: '5k'|'10k'|'half'|'full' 또는 숫자(km) → { key, km }
  function parseDistanceParam(v) {
    if (v === null || v === undefined || v === '') return null;
    var s = String(v).trim();
    if (DISTANCES[s]) return { key: s, km: DISTANCES[s].km };
    var n = parseFloat(s);
    if (isNum(n) && n > 0 && n <= 300) return { key: 'custom', km: n };
    return null;
  }

  // 숫자 거리(km) → 가장 가까운 표준 종목 키
  function nearestDistanceKey(km) {
    var best = 'full';
    var gap = Infinity;
    Object.keys(DISTANCES).forEach(function (k) {
      var d = Math.abs(DISTANCES[k].km - km);
      if (d < gap) { gap = d; best = k; }
    });
    return best;
  }

  // 같은 수행력(VDOT)을 다른 거리의 기록으로 환산. 예: 15K 1:10:00 → 10K 기록
  function equivalentTime(km, sec, targetKm) {
    if (!isNum(km) || !isNum(sec) || km <= 0 || sec <= 0) return 0;
    if (!isNum(targetKm) || targetKm <= 0) return 0;
    var vdot = vdotFromRace(km * 1000, sec);
    return raceTimeForVdot(vdot, targetKm * 1000);
  }

  /* ---------------- 기타 ---------------- */

  function sum(arr) {
    var s = 0;
    for (var i = 0; i < arr.length; i++) s += arr[i];
    return s;
  }


  /* 미니 막대그래프 SVG 문자열. items: [{label, value, text, dim}]
     value 가 클수록 막대가 높다. width 는 그릴 상자의 실제 폭(px), height 는 고정 높이. */
  function miniBarChartSVG(items, opts) {
    opts = opts || {};
    var W = Math.max(240, Math.round(opts.width || 600));
    var H = opts.height || 196;
    var n = items.length;
    if (!n) return '';
    var top = 20, bottom = 24, left = 4, right = 4;
    var plotH = H - top - bottom;
    var vals = items.map(function (d) { return Number(d.value) || 0; });
    var max = Math.max.apply(null, vals);
    var min = opts.min != null ? opts.min : 0;
    if (max <= min) max = min + 1;
    var slot = (W - left - right) / n;
    var bw = Math.min(56, slot * 0.62);
    var esc = function (t) { return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;'); };
    var out = ['<svg xmlns="http://www.w3.org/2000/svg" width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(opts.label || '그래프') + '">'];
    out.push('<line class="mc-axis" x1="' + left + '" y1="' + (H - bottom) + '" x2="' + (W - right) + '" y2="' + (H - bottom) + '"/>');
    items.forEach(function (d, i) {
      var v = Math.max(min, Number(d.value) || 0);
      var h = Math.max(3, (v - min) / (max - min) * plotH);
      var cx = left + slot * i + slot / 2;
      var x = cx - bw / 2, y = H - bottom - h;
      out.push('<rect class="mc-bar' + (d.dim ? ' dim' : '') + '" x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + h.toFixed(1) + '" rx="4"/>');
      out.push('<text class="mc-val" x="' + cx.toFixed(1) + '" y="' + (y - 5).toFixed(1) + '" text-anchor="middle">' + esc(d.text != null ? d.text : v) + '</text>');
      out.push('<text class="mc-lab" x="' + cx.toFixed(1) + '" y="' + (H - 7) + '" text-anchor="middle">' + esc(d.label) + '</text>');
    });
    out.push('</svg>');
    return out.join('');
  }

  return {
    KM_PER_MILE: KM_PER_MILE,
    DISTANCES: DISTANCES,
    TYPICAL_TIMES: TYPICAL_TIMES,
    adjustTimeForDistance: adjustTimeForDistance,
    clamp: clamp,
    pad2: pad2,
    formatPace: formatPace,
    formatTime: formatTime,
    formatHms: formatHms,
    parseTime: parseTime,
    hmsToSec: hmsToSec,
    secToHms: secToHms,
    paceFromTime: paceFromTime,
    timeFromPace: timeFromPace,
    toMilePace: toMilePace,
    toKmh: toKmh,
    pctVo2maxAtMinutes: pctVo2maxAtMinutes,
    vo2FromVelocity: vo2FromVelocity,
    velocityFromVo2: velocityFromVo2,
    vo2FromPace: vo2FromPace,
    paceFromVo2: paceFromVo2,
    vdotFromRace: vdotFromRace,
    raceTimeForVdot: raceTimeForVdot,
    zonesForVdot: zonesForVdot,
    VDOT_TIERS: VDOT_TIERS,
    vdotTier: vdotTier,
    racePredictions: racePredictions,
    carbTargets: carbTargets,
    fluidTargets: fluidTargets,
    sodiumTargets: sodiumTargets,
    buildFuelPlan: buildFuelPlan,
    buildSplitPlan: buildSplitPlan,
    formatKmLabel: formatKmLabel,
    hrMaxFromAge: hrMaxFromAge,
    hrReserve: hrReserve,
    hrZones: hrZones,
    HR_ZONE_DEFS: HR_ZONE_DEFS,
    SHOE_TYPES: SHOE_TYPES,
    SHOE_WEIGHTS: SHOE_WEIGHTS,
    SHOE_SURFACES: SHOE_SURFACES,
    shoeLife: shoeLife,
    strideCmFromCadence: strideCmFromCadence,
    paceFromCadenceStride: paceFromCadenceStride,
    cadenceSummary: cadenceSummary,
    TREADMILL_GRADES: TREADMILL_GRADES,
    treadmillVo2: treadmillVo2,
    treadmillSpeedForVo2: treadmillSpeedForVo2,
    treadmillSummary: treadmillSummary,
    dewPoint: dewPoint,
    heatIndex: heatIndex,
    heatPenalty: heatPenalty,
    weatherPace: weatherPace,
    taperRatios: taperRatios,
    taperPlan: taperPlan,
    buildProgression: buildProgression,
    readQuery: readQuery,
    buildQuery: buildQuery,
    parseSecondsParam: parseSecondsParam,
    parsePaceParam: parsePaceParam,
    parseDistanceParam: parseDistanceParam,
    nearestDistanceKey: nearestDistanceKey,
    equivalentTime: equivalentTime,
    daysBetween: daysBetween,
    weeksUntilRace: weeksUntilRace,
    RACES: RACES,
    raceById: raceById,
    parseDayStr: parseDayStr,
    addDaysStr: addDaysStr,
    formatDateKo: formatDateKo,
    formatDateYmdKo: formatDateYmdKo,
    formatDateLongKo: formatDateLongKo,
    raceSchedule: raceSchedule,
    checklistGroups: checklistGroups,
    checklistIds: checklistIds,
    seasonForRaceDate: seasonForRaceDate,
    MY_RACE_KEY: MY_RACE_KEY,
    normMyRace: normMyRace,
    readMyRace: readMyRace,
    saveMyRace: saveMyRace,
    clearMyRace: clearMyRace,
    myRaceFromRace: myRaceFromRace,
    myRaceFromCustom: myRaceFromCustom,
    readChecklistSet: readChecklistSet,
    readChecklistChecks: readChecklistChecks,
    checklistProgress: checklistProgress,
    CARD_FOOTER: CARD_FOOTER,
    paceCardSpec: paceCardSpec,
    vdotCardSpec: vdotCardSpec,
    splitCardSpec: splitCardSpec,
    sum: sum,
    miniBarChartSVG: miniBarChartSVG,
    DEFAULT_GEL_CARBS: DEFAULT_GEL_CARBS
  };
});
