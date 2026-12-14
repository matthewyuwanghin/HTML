/* ===== MPF 分頁（宏利 + 永明）===== */
(function(){
  var MD = window.__MPF__ || null;
  var HF = window.__MPF_FULL__ || null;   // 完整 mpf.json（如果內嵌）
  var prov = 'all', q = '', sortKey = null, sortDir = 1, openCode = null;

  function esc(s){ return String(s==null?'':s).replace(/[&<>"]/g, function(c){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
  function pct(v, d){
    if(v==null) return '<span style="color:var(--faint)">\u2014</span>';
    var n = Number(v).toFixed(d==null?2:d);
    return '<span class="'+(v>0?'up':v<0?'dn':'')+'">'+(v>0?'+':'')+n+'%</span>';
  }
  function num(v, d){
    if(v==null) return '<span style="color:var(--faint)">\u2014</span>';
    return Number(v).toLocaleString('en-US',{minimumFractionDigits:d==null?4:d,
      maximumFractionDigits:d==null?4:d});
  }
  function spark(hist){
    if(!hist || hist.length<3) return '<span style="color:var(--faint)">\u2014</span>';
    var vals=[], i;
    for(i=0;i<hist.length;i++) if(hist[i][1]) vals.push(hist[i][1]);
    if(vals.length<3) return '<span style="color:var(--faint)">\u2014</span>';
    // 抽稀到最多 60 點
    var step=Math.max(1,Math.ceil(vals.length/60)), pts=[];
    for(i=0;i<vals.length;i+=step) pts.push(vals[i]);
    if(pts[pts.length-1]!==vals[vals.length-1]) pts.push(vals[vals.length-1]);
    var lo=Math.min.apply(null,pts), hi=Math.max.apply(null,pts), rng=(hi-lo)||1;
    var W=118, H=30, n=pts.length, xy=[];
    for(i=0;i<n;i++){
      var x=(4+(W-8)*(i/(n-1))).toFixed(1);
      var y=(H-3-((pts[i]-lo)/rng)*(H-6)).toFixed(1);
      xy.push(x+','+y);
    }
    var up=pts[n-1]>=pts[0];
    return '<svg class="mf-spark" viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="none">'+
      '<polyline points="'+xy.join(' ')+'" fill="none" stroke="'+(up?'#22c55e':'#ef4444')+
      '" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/></svg>';
  }
  function provCls(p){ return /宏利/.test(p)?'manu':'sun'; }
  function provShort(p){ return /宏利/.test(p)?'宏利':'永明'; }
  function riskCls(r){ return r?'mfr-'+Math.max(1,Math.min(7,Math.round(r))):''; }

  function rows(){
    var list = (MD && MD.funds) || [];
    return list.filter(function(f){
      if(prov!=='all' && provShort(f.provider)!==prov) return false;
      if(q){
        var s=(f.name+' '+f.code+' '+f.asset_class+' '+(f.unit_class||'')).toLowerCase();
        if(s.indexOf(q.toLowerCase())<0) return false;
      }
      return true;
    }).sort(function(a,b){
      if(!sortKey) return 0;
      var A=a[sortKey], B=b[sortKey];
      if(sortKey==='name'||sortKey==='provider'||sortKey==='asset_class'){
        A=String(A||''); B=String(B||'');
        return sortDir*A.localeCompare(B,'zh-Hant-HK');
      }
      if(sortKey==='risk'){ A=A==null?99:A; B=B==null?99:B; }
      if(A==null && B==null) return 0;
      if(A==null) return 1;
      if(B==null) return -1;
      return sortDir*(A-B);
    });
  }

  function detailRow(f, cols){
    var cv = f.cum_return || {}, cal = f.calendar_returns || {};
    var calKeys = Object.keys(cal).sort().reverse();
    var calHtml = calKeys.length
      ? calKeys.map(function(k){ return '<i>'+esc(k)+' '+pct(cal[k],1)+'</i>'; }).join('')
      : '<i style="color:var(--faint)">\u2014</i>';
    var kv = [];
    kv.push('<span>\u6210\u7acb<b>'+esc(f.launch||'\u2014')+'</b></span>');
    kv.push('<span>\u98a8\u96aa\u7d1a\u5225<b>'+(f.risk==null?'\u2014':f.risk)+'</b></span>');
    kv.push('<span>\u8cc7\u7522\u985e\u5225<b>'+esc(f.asset_class||'\u2014')+
            (f.unit_class&&f.unit_class!=='\u2014'?' \u00b7 \u55ae\u4f4d '+esc(f.unit_class):'')+'</b></span>');
    kv.push('<span>\u4f30\u503c\u65e5<b>'+esc(f.as_of||'\u2014')+'</b></span>');
    if(cv.YTD!=null) kv.push('<span>YTD<b>'+pct(cv.YTD,2)+'</b></span>');
    if(cv.SIP!=null) kv.push('<span>\u6210\u7acb\u81f3\u4eca<b>'+pct(cv.SIP,2)+'</b></span>');
    if(f.interest_rate!=null&&f.interest_rate>0)
      kv.push('<span>\u5e74\u5229\u7387<b>'+f.interest_rate.toFixed(3)+'%</b></span>');
    var obj = f.objective ? '<div class="mpfd-obj">'+esc(f.objective).replace(/\r?\n/g,'<br>')+'</div>' : '';
    return '<tr class="mpf-detail"><td colspan="'+cols+'">'+
      '<div class="mpfd-kv">'+kv.join('')+'</div>'+
      (calKeys.length?'<div class="mpfd-cal"><span style="font-size:10.5px;color:var(--faint);'+
        'margin-right:4px">\u66c6\u5e74\u56de\u5831</span>'+calHtml+'</div>':'')+
      obj+'</td></tr>';
  }

  function draw(){
    var host = document.getElementById('mpfbody');
    if(!host) return;
    var list = rows();
    var h = '<div class="card" style="overflow:auto">'+
      '<table class="mpftable"><thead><tr>'+
      '<th class="l" data-s="name">\u6210\u4efd\u57fa\u91d1</th>'+
      '<th class="l hide-sm" data-s="asset_class">\u985e\u5225</th>'+
      '<th data-s="risk">\u98a8\u96aa</th>'+
      '<th data-s="nav">\u55ae\u4f4d\u8cc7\u7522\u6de8\u503c</th>'+
      '<th data-s="change_pct">\u4e00\u65e5</th>'+
      '<th data-s="c1">1\u5e74</th><th data-s="c3">3\u5e74</th><th data-s="c5">5\u5e74</th>'+
      '<th class="hide-sm">\u8d70\u52e2 1\u5e74</th>'+
      '</tr></thead><tbody>';

    if(!list.length){
      h += '<tr><td colspan="9" style="padding:34px;text-align:center;color:var(--faint)">'+
        '\u6c92\u7b26\u5408\u689d\u4ef6\u5605\u57fa\u91d1</td></tr>';
    }
    list.forEach(function(f){
      var cv = f.cum_return || {};
      var c1 = cv['1Y'], c3 = cv['3Y'], c5 = cv['5Y'];
      var isOpen = openCode === f.code;
      h += '<tr class="mrow'+(isOpen?' on':'')+'" data-code="'+esc(f.code)+'">'+
        '<td class="l"><div class="mf-name"><span class="mf-prov '+provCls(f.provider)+'">'+
          provShort(f.provider)+'</span>'+
          esc(String(f.name||'').replace(/^(宏利|永明)\s*/,''))+
          (f.unit_class && f.unit_class!=='\u2014' && f.unit_class!=='' ?
            '<span class="mf-unit">'+esc(f.unit_class)+'</span>':'')+
          '</div><div class="mf-code">'+esc(f.code)+'</div></td>'+
        '<td class="l hide-sm"><span class="mf-ac">'+esc(f.asset_class||'\u2014')+'</span></td>'+
        '<td>'+(f.risk!=null?'<span class="mf-risk '+riskCls(f.risk)+'">'+f.risk+'</span>':
          '<span style="color:var(--faint)">\u2014</span>')+'</td>'+
        '<td>'+(f.interest_rate?
          '<span style="color:var(--cyan);font-weight:800">'+f.interest_rate.toFixed(3)+'%</span>':
          num(f.nav, 4))+'</td>'+
        '<td>'+pct(f.change_pct,2)+'</td>'+
        '<td>'+pct(c1,2)+'</td>'+
        '<td>'+pct(c3,2)+'</td>'+
        '<td>'+pct(c5,2)+'</td>'+
        '<td class="hide-sm">'+spark(f.history)+'</td>'+
        '</tr>';
      if(isOpen) h += detailRow(f, 9);
    });
    h += '</tbody></table><div class="mpftip">\u986f\u793a '+list.length+' / '+
      ((MD&&MD.funds)||[]).length+' \u96bb\u57fa\u91d1 \u00b7 '+
      (MD?esc(MD.generated):'')+' \u00b7 \u6395\u4e00\u4e0b\u6bcf\u884c\u770b\u8a73\u60c5</div></div>';
    host.innerHTML = h;

    host.querySelectorAll('thead th[data-s]').forEach(function(th){
      th.onclick = function(){
        var k = th.dataset.s;
        if(sortKey===k) sortDir*=-1; else { sortKey=k; sortDir = (k==='name'||k==='provider'||k==='asset_class')?1:-1; }
        draw();
      };
    });
    host.querySelectorAll('tr.mrow').forEach(function(tr){
      tr.onclick = function(){
        openCode = (openCode===tr.dataset.code) ? null : tr.dataset.code;
        draw();
      };
    });
  }

  function stats(){
    var host = document.getElementById('mpfstats');
    if(!host || !MD) return;
    var f = MD.funds || [];
    var manu = f.filter(function(x){return provShort(x.provider)==='宏利'}).length;
    var sun = f.length - manu;
    var dates = f.map(function(x){return x.as_of}).filter(Boolean).sort();
    var latest = dates.length ? dates[dates.length-1] : '\u2014';
    var nHist = 0;
    f.forEach(function(x){ if(x.history && x.history.length>nHist) nHist=x.history.length; });
    host.innerHTML =
      '<div class="stat"><div class="stat-k">\u57fa\u91d1\u7e3d\u6578</div><div class="stat-v">'+f.length+
        '</div><div class="stat-s">\u5b8f\u5229 '+manu+' \u00b7 \u6c38\u660e '+sun+'</div></div>'+
      '<div class="stat"><div class="stat-k">\u6700\u65b0\u4f30\u503c\u65e5</div><div class="stat-v" '+
        'style="font-size:15px">'+esc(latest)+'</div><div class="stat-s">\u5b98\u65b9\u6bcf\u65e5 NAV</div></div>'+
      '<div class="stat"><div class="stat-k">\u6b77\u53f2\u7b46\u6578</div><div class="stat-v">'+nHist+
        '</div><div class="stat-s">\u6bcf\u96bb\u57fa\u91d1</div></div>'+
      '<div class="stat"><div class="stat-k">\u98a8\u96aa\u7d1a\u5225</div><div class="stat-v" style="font-size:15px">'+
        '1 \u2013 7</div><div class="stat-s">1 \u4f4e \u00b7 7 \u9ad8</div></div>'+
      '<div class="stat"><div class="stat-k">\u6578\u64da\u4f86\u6e90</div><div class="stat-v" style="font-size:15px">'+
        '\u5b98\u65b9 API</div><div class="stat-s">\u5b8f\u5229 + \u6c38\u660e</div></div>';
  }

  function init(){
    if(!MD){
      var b=document.getElementById('mpfbody');
      if(b) b.innerHTML='<div class="note">\u5c1a\u672a\u6709 MPF \u8cc7\u6599 \u2014 '+
        '\u8acb\u5148\u57f7\u884c <code>python3 mpf/fetch_mpf.py --history 260</code></div>';
      return;
    }
    var pb = document.querySelectorAll('#mpfprov .chip');
    pb.forEach(function(b){
      b.classList.toggle('on', b.dataset.p===prov);
      b.onclick=function(){
        pb.forEach(function(x){x.classList.remove('on')});
        b.classList.add('on'); prov=b.dataset.p; openCode=null; draw();
      };
    });
    var qq = document.getElementById('mpfq');
    if(qq) qq.oninput=function(){ q=qq.value.trim(); openCode=null; draw(); };
    stats(); draw();
  }

  // Tab 切換
  window.ssTab = function(name){
    var isMpf = name==='mpf';
    var s = document.getElementById('tab-stocks'), m = document.getElementById('tab-mpf');
    if(s) s.style.display = isMpf?'none':'block';
    if(m) m.style.display = isMpf?'block':'none';
    document.querySelectorAll('.tab[data-tab]').forEach(function(t){
      t.classList.toggle('on', t.dataset.tab===name);
    });
    try{ localStorage.setItem('ss_tab', name); }catch(e){}
    if(isMpf) init.mpfdone || (init(), init.mpfdone=true);
  };
  window.__mpfInit = init;

  // 開機：如果 localStorage 記住上一次係 MPF 就自動切過去
  document.addEventListener('DOMContentLoaded', function(){
    var last='stocks';
    try{ last=localStorage.getItem('ss_tab')||'stocks'; }catch(e){}
    if(window.location.hash==='#mpf') last='mpf';
    if(last==='mpf') window.ssTab('mpf');
  });
})();
