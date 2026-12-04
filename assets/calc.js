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

  /* ---------------- 기타 ---------------- */

  function sum(arr) {
    var s = 0;
    for (var i = 0; i < arr.length; i++) s += arr[i];
    return s;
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
    racePredictions: racePredictions,
    carbTargets: carbTargets,
    fluidTargets: fluidTargets,
    sodiumTargets: sodiumTargets,
    buildFuelPlan: buildFuelPlan,
    buildSplitPlan: buildSplitPlan,
    formatKmLabel: formatKmLabel,
    sum: sum,
    DEFAULT_GEL_CARBS: DEFAULT_GEL_CARBS
  };
});
