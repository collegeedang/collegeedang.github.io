/* ==========================================================================
   데일리 툴 허브 · 결과 카드 이미지 (1080 × 1350 PNG)
   - 외부 라이브러리 없이 <canvas> 만으로 그립니다.
   - 입력은 RH.paceCardSpec / RH.vdotCardSpec / RH.splitCardSpec 이 만든 스펙 객체입니다.
   - ES5 문법 (구형 브라우저·검사 스크립트 호환)
   ========================================================================== */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  } else {
    root.RHCard = api;
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var W = 1080;
  var H = 1350;
  var PAD = 76;

  var FONT_SANS = '"Pretendard","Noto Sans KR","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif';
  var FONT_MONO = '"SF Mono","D2Coding",ui-monospace,"Menlo","Consolas",monospace';

  var COLOR = {
    text: '#eafff6',
    textSoft: '#c7e2d7',
    muted: '#93b3a7',
    accent: '#2ee59d',
    accentDeep: '#0f9d6b',
    panel: 'rgba(255,255,255,0.055)',
    panelLine: 'rgba(255,255,255,0.10)',
    divider: 'rgba(255,255,255,0.09)'
  };

  function roundRect(ctx, x, y, w, h, r) {
    var rr = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rr, y);
    ctx.lineTo(x + w - rr, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + rr);
    ctx.lineTo(x + w, y + h - rr);
    ctx.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
    ctx.lineTo(x + rr, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - rr);
    ctx.lineTo(x, y + rr);
    ctx.quadraticCurveTo(x, y, x + rr, y);
    ctx.closePath();
  }

  function font(size, weight, mono) {
    return (weight || 700) + ' ' + size + 'px ' + (mono ? FONT_MONO : FONT_SANS);
  }

  // 주어진 폭에 맞도록 글자 크기를 줄여 그린다. (잘림 방지)
  function fitFont(ctx, text, maxWidth, size, weight, mono, min) {
    var s = size;
    var floor = min || 18;
    while (s > floor) {
      ctx.font = font(s, weight, mono);
      if (ctx.measureText(text).width <= maxWidth) return s;
      s -= 2;
    }
    return s;
  }

  function letterSpaced(ctx, text, x, y, spacing) {
    var chars = String(text).split('');
    var cx = x;
    for (var i = 0; i < chars.length; i++) {
      ctx.fillText(chars[i], cx, y);
      cx += ctx.measureText(chars[i]).width + spacing;
    }
  }

  function drawBackground(ctx) {
    var bg = ctx.createLinearGradient(0, 0, W * 0.35, H);
    bg.addColorStop(0, '#0c211b');
    bg.addColorStop(0.55, '#0a1a15');
    bg.addColorStop(1, '#071310');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    // 오른쪽 위 은은한 초록 빛
    var glow = ctx.createRadialGradient(W - 60, 120, 0, W - 60, 120, 620);
    glow.addColorStop(0, 'rgba(46,229,157,0.20)');
    glow.addColorStop(0.5, 'rgba(15,157,107,0.07)');
    glow.addColorStop(1, 'rgba(15,157,107,0)');
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, W, H);

    // 왼쪽 아래 옅은 빛
    var glow2 = ctx.createRadialGradient(90, H - 60, 0, 90, H - 60, 520);
    glow2.addColorStop(0, 'rgba(46,229,157,0.10)');
    glow2.addColorStop(1, 'rgba(46,229,157,0)');
    ctx.fillStyle = glow2;
    ctx.fillRect(0, 0, W, H);
  }

  function drawTopBar(ctx) {
    var g = ctx.createLinearGradient(0, 0, W, 0);
    g.addColorStop(0, COLOR.accent);
    g.addColorStop(0.6, COLOR.accentDeep);
    g.addColorStop(1, 'rgba(15,157,107,0.15)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, 10);
  }

  function drawHeader(ctx, spec) {
    var y = PAD + 34;

    // 작은 마크
    ctx.fillStyle = COLOR.accent;
    roundRect(ctx, PAD, y - 20, 12, 24, 6);
    ctx.fill();

    ctx.fillStyle = COLOR.muted;
    ctx.font = font(22, 700, false);
    letterSpaced(ctx, 'DAILY TOOL HUB', PAD + 26, y, 3.2);

    // 도구 이름
    ctx.fillStyle = COLOR.text;
    var toolSize = fitFont(ctx, spec.tool || '', W - PAD * 2, 46, 800, false, 28);
    ctx.font = font(toolSize, 800, false);
    ctx.fillText(spec.tool || '', PAD, y + 74);

    ctx.strokeStyle = COLOR.divider;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(PAD, y + 112);
    ctx.lineTo(W - PAD, y + 112);
    ctx.stroke();

    return y + 112;
  }

  function drawHeadline(ctx, spec, top) {
    var headline = String(spec.headline || '');
    var unit = String(spec.unit || '');
    var maxWidth = W - PAD * 2 - (unit ? 190 : 0);
    var size = fitFont(ctx, headline, maxWidth, 150, 800, true, 58);

    ctx.fillStyle = COLOR.text;
    ctx.font = font(size, 800, true);
    ctx.textBaseline = 'alphabetic';
    ctx.fillText(headline, PAD, top + 150);

    if (unit) {
      var hw = ctx.measureText(headline).width;
      ctx.fillStyle = COLOR.accent;
      ctx.font = font(Math.max(32, Math.round(size * 0.30)), 700, false);
      ctx.fillText(unit, PAD + hw + 18, top + 144);
    }

    var sub = String(spec.sub || '');
    var subSize = fitFont(ctx, sub, W - PAD * 2, 33, 600, false, 22);
    ctx.fillStyle = COLOR.textSoft;
    ctx.font = font(subSize, 600, false);
    ctx.fillText(sub, PAD, top + 214);

    return top + 214;
  }

  function drawMetrics(ctx, metrics, top) {
    if (!metrics || !metrics.length) return top;
    var gap = 22;
    var n = Math.min(3, metrics.length);
    var boxW = (W - PAD * 2 - gap * (n - 1)) / n;
    var boxH = 136;

    for (var i = 0; i < n; i++) {
      var x = PAD + i * (boxW + gap);
      ctx.fillStyle = COLOR.panel;
      roundRect(ctx, x, top + 30, boxW, boxH, 22);
      ctx.fill();
      ctx.strokeStyle = COLOR.panelLine;
      ctx.lineWidth = 2;
      ctx.stroke();

      var label = String(metrics[i].label || '');
      var value = String(metrics[i].value || '');

      ctx.fillStyle = COLOR.muted;
      var lSize = fitFont(ctx, label, boxW - 36, 24, 600, false, 16);
      ctx.font = font(lSize, 600, false);
      ctx.fillText(label, x + 20, top + 78);

      ctx.fillStyle = COLOR.text;
      var vSize = fitFont(ctx, value, boxW - 36, 38, 800, true, 18);
      ctx.font = font(vSize, 800, true);
      ctx.fillText(value, x + 20, top + 130);
    }
    return top + 30 + boxH;
  }

  function drawTable(ctx, spec, top) {
    var rows = spec.rows || [];
    if (!rows.length) return;

    ctx.fillStyle = COLOR.accent;
    ctx.font = font(24, 800, false);
    letterSpaced(ctx, String(spec.tableTitle || ''), PAD, top + 56, 0.6);

    var listTop = top + 88;
    var bottom = H - 198;
    var rowH = Math.min(74, Math.max(34, (bottom - listTop) / rows.length));
    var rowFont = Math.max(19, Math.min(31, Math.round(rowH * 0.66)));
    var noteFont = Math.max(17, Math.min(25, Math.round(rowH * 0.56)));
    var valueMax = 300;

    for (var i = 0; i < rows.length; i++) {
      var y = listTop + rowH * i;
      var base = y + rowH * 0.68;

      ctx.fillStyle = COLOR.text;
      var label = String(rows[i].label || '');
      var lSize = fitFont(ctx, label, W - PAD * 2 - valueMax - (rows[i].note ? 150 : 0), rowFont, 600, false, 16);
      ctx.textAlign = 'left';
      ctx.font = font(lSize, 600, false);
      ctx.fillText(label, PAD, base);

      if (rows[i].note) {
        ctx.fillStyle = COLOR.muted;
        ctx.textAlign = 'right';
        ctx.font = font(noteFont, 500, true);
        ctx.fillText(String(rows[i].note), W - PAD - valueMax - 24, base);
      }

      ctx.fillStyle = COLOR.text;
      ctx.textAlign = 'right';
      var vSize = fitFont(ctx, String(rows[i].value || ''), valueMax - 10, rowFont, 700, true, 17);
      ctx.font = font(vSize, 700, true);
      ctx.fillText(String(rows[i].value || ''), W - PAD, base);
      ctx.textAlign = 'left';

      ctx.strokeStyle = COLOR.divider;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(PAD, y + rowH - 1);
      ctx.lineTo(W - PAD, y + rowH - 1);
      ctx.stroke();
    }
  }

  function drawFooter(ctx, spec) {
    var y = H - 96;
    ctx.strokeStyle = COLOR.divider;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(PAD, y - 34);
    ctx.lineTo(W - PAD, y - 34);
    ctx.stroke();

    ctx.fillStyle = COLOR.accent;
    roundRect(ctx, PAD, y - 12, 10, 20, 5);
    ctx.fill();

    var text = String(spec.footer || '데일리 툴 허브 · collegeedang.github.io');
    ctx.fillStyle = COLOR.muted;
    var size = fitFont(ctx, text, W - PAD * 2 - 30, 26, 600, false, 18);
    ctx.font = font(size, 600, false);
    ctx.fillText(text, PAD + 24, y + 6);
  }

  function draw(spec, canvas) {
    if (!spec) return null;
    var cv = canvas || document.createElement('canvas');
    cv.width = W;
    cv.height = H;
    var ctx = cv.getContext('2d');
    if (!ctx) return null;

    ctx.clearRect(0, 0, W, H);
    drawBackground(ctx);
    drawTopBar(ctx);

    var y = drawHeader(ctx, spec);
    y = drawHeadline(ctx, spec, y + 30);
    y = drawMetrics(ctx, spec.metrics, y);
    drawTable(ctx, spec, y + 40);
    drawFooter(ctx, spec);
    return cv;
  }

  // 현재 페이지의 도구 이름(/pace/ → pace). 통계용이며 입력값은 보내지 않는다.
  function currentTool() {
    var path = '/';
    try {
      if (typeof window !== 'undefined' && window.location && window.location.pathname) {
        path = window.location.pathname;
      }
    } catch (e) { path = '/'; }
    var parts = String(path).replace(/[?#].*$/, '').split('/');
    for (var i = 0; i < parts.length; i++) {
      var p = parts[i];
      if (p && p !== '.' && p !== '..') return p.toLowerCase();
    }
    return 'home';
  }

  function saveCanvas(canvas, filename) {
    if (typeof window !== 'undefined' && window.hubTrack) {
      try {
        window.hubTrack('card_download', { tool_name: currentTool() });
      } catch (e) { /* 통계 실패는 저장을 막지 않는다 */ }
    }
    var save = function (url) {
      var a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    };
    if (canvas.toBlob) {
      canvas.toBlob(function (blob) {
        if (!blob) {
          save(canvas.toDataURL('image/png'));
          return;
        }
        var url = window.URL.createObjectURL(blob);
        save(url);
        setTimeout(function () { window.URL.revokeObjectURL(url); }, 5000);
      }, 'image/png');
    } else {
      save(canvas.toDataURL('image/png'));
    }
  }

  // 스펙을 그려 PNG 파일로 내려받는다. 저장한 파일 이름을 돌려준다.
  function download(spec, filename) {
    var name = filename || 'daily-tool-hub-card.png';
    var canvas = draw(spec);
    if (!canvas) return '';
    saveCanvas(canvas, name);
    return name;
  }

  function fileName(prefix) {
    var d = new Date();
    var p = function (n) { return (n < 10 ? '0' : '') + n; };
    return 'daily-tool-hub-' + (prefix || 'card') + '-' +
      d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + '.png';
  }

  return {
    W: W,
    H: H,
    draw: draw,
    download: download,
    fileName: fileName,
    colors: COLOR
  };
});
