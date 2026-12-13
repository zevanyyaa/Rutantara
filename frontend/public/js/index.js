/* Rutantara GeoHazard Observatory — public read-only dashboard. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const set = (id,v) => { if ($(id).textContent !== String(v)) $(id).textContent = v; };
  const num = (v,d=1) => v == null || !Number.isFinite(Number(v)) ? "—" : Number(v).toLocaleString("id-ID",{maximumFractionDigits:d,minimumFractionDigits:d});
  const count = v => Number(v).toLocaleString("id-ID");
  const fmtTime = v => v && Number.isFinite(Date.parse(v)) ? RT.fmt.waktu(v) : "Waktu tidak tersedia";
  const states = {ok:"Data mutakhir",stale:"Data tersimpan",unavailable:"Sumber tidak tersedia",not_configured:"Belum dikonfigurasi",auth_required:"Butuh autentikasi",invalid_response:"Format tidak cocok",loading:"Memuat",archive:"Referensi historis"};
  const feeds = {bmkg_latest:"BMKG · terbaru",bmkg_significant:"BMKG · M≥5",bmkg_felt:"BMKG · dirasakan",usgs:"USGS · katalog 7 hari",stations:"EarthScope · metadata stasiun",magma_earthquake:"MAGMA API · analisis gempa / tsunami",magma_landslide:"MAGMA API · gerakan tanah",pvmbg_web_earthquake:"Badan Geologi · arsip analisis gempa",pvmbg_web_landslide:"Badan Geologi · arsip gerakan tanah",magma_seismic:"PVMBG · seismogram",magma_volcano:"PVMBG · aktivitas gunung api",magma_cap:"PVMBG · CAP VONA/VEN",magma_summary:"PVMBG · ringkasan"};
  const defaultFeed = {state:"loading",data:null,message:null,fetched_at:null};
  let snapshot = null, browserOffline = false, loading = false, selected = null, pinMode = false, userMarker = null, nearCircle = null, reportTab = "magma_earthquake", reportLimit = 6, archiveRows = [], archivePage = 1, archiveParams = null, archiveSeq=0, detailSeq=0, lookupSeq=0;
  let reportArchive = null, reportRequest = 0, reportTimer, reportLoading = false, renderedReports = null;
  const charts = {}, wms = new Map(), mapMarkers = new Map();
  const compactMap = matchMedia("(max-width: 760px)");
  const pointHint = $("location-label").textContent;
  const zoneDialog = $("zone-dialog");
  let confirmedPoint = null, checkingPoint = null, gpsRequest = 0;
  let nearbySignature;
  let mapSelection = null;
  let stationLimit=12;
  const SNAPSHOT_KEY="rt_public_geohazard_v4";
  try { const saved=JSON.parse(localStorage.getItem(SNAPSHOT_KEY)||"null"); if(saved?.feeds){snapshot=saved;browserOffline=true;} }catch{}
  const feed = name => {
    const f = snapshot?.feeds?.[name] || defaultFeed;
    // Bundled reference links are historical, not a live fetch or disk snapshot.
    if(f.state==="archive" && name.startsWith("pvmbg_web_"))return f;
    if(f.data != null && (!f.fetched_at || !Number.isFinite(Date.parse(f.fetched_at)) || Date.now()-Date.parse(f.fetched_at)>(Math.min(604800,Number(f.cache?.max_stale_seconds)||21600))*1000))return {...f,state:"unavailable",data:null,message:"Snapshot melewati batas usia sumber."};
    return browserOffline && f.data != null ? {...f,state:"stale",message:"Koneksi ke Rutantara terputus; snapshot sebelumnya."} : browserOffline && f.state === "loading" ? {...f,state:"unavailable",message:"Gateway Rutantara tidak terhubung."} : f;
  };
  const items = name => Array.isArray(feed(name).data) ? feed(name).data : [];
  function reportSource(name){
    const primary=feed(name);
    const alternate={magma_earthquake:"pvmbg_web_earthquake",magma_landslide:"pvmbg_web_landslide"}[name];
    if(!alternate || (Array.isArray(primary.data)&&primary.data.length))return {name,f:primary};
    const web=feed(alternate);
    return Array.isArray(web.data)&&web.data.length ? {name:alternate,f:web,primary} : {name,f:primary};
  }
  const stateText = f => states[f.state] || f.state;
  const sourceNote = f => stateText(f)+(f.fetched_at ? " · diperbarui "+fmtTime(f.fetched_at) : "");
  const renderState = (el,f) => {el.dataset.state=f.state;el.textContent=stateText(f);};
  const empty = t => `<div class="geo-empty">${esc(t)}</div>`;
  const officialHosts = new Set(["magma.esdm.go.id","vsi.esdm.go.id","magma.vsi.esdm.go.id","www.bmkg.go.id","data.bmkg.go.id","earthquake.usgs.gov","static.bmkg.go.id","service.earthscope.org","geologi.esdm.go.id"]);
  function safeLink(url) {try {const u=new URL(url);return u.protocol==="https:" && officialHosts.has(u.hostname) && !u.username && !u.password && (!u.port || u.port==="443") ? u.href : null;} catch {return null;}}
  function link(url,label) {const u=safeLink(url);return u?`<a class="geo-link" href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`:"";}
  async function api(path, options={}) {
    const ctl=new AbortController();const timer=setTimeout(()=>ctl.abort(),28000);
    try {const r=await fetch(RT.API_BASE+path,{cache:"no-store",credentials:"same-origin",...options,signal:ctl.signal});
      if(!r.ok) {let detail="HTTP "+r.status;try{const j=await r.json();if(typeof j.detail==="string")detail=j.detail;}catch{}throw new Error(detail);}
      return await r.json();
    } finally {clearTimeout(timer);}
  }
  RT.ui.initTheme();
  $("navbar").innerHTML=RT.ui.navbar([{href:"#peta",label:"Peta"},{href:"#observatorium",label:"Observatorium"},{href:"#seismik",label:"Seismik"},{href:"#geologi",label:"Geologi"},{href:"#arsip",label:"Arsip"},{href:"/app/user/index.html",label:"Ruang warga"}]);
  RT.ui.tzSelector();
  const map=RT.map.create("map",{zoom:5,minZoom:3});
  map.getContainer().setAttribute("aria-label", "Peta kejadian. Daftar kejadian tersedia setelah peta.");
  const stationLayer=L.layerGroup();
  const quakeLayer=L.layerGroup().addTo(map), landslideLayer=L.layerGroup().addTo(map), capLayer=L.layerGroup().addTo(map), locationLayer=L.layerGroup().addTo(map);
  // The original bundled boundaries are illustrative, not verified administrative polygons.
  // Don't render them as authoritative hazard or administrative layers.
  const hasCoords=g=>g.lat!=null&&g.lon!=null&&Number.isFinite(Number(g.lat))&&Number.isFinite(Number(g.lon))&&g.lat>=-11.5&&g.lat<=6.5&&g.lon>=94.5&&g.lon<=141.5;
  const stamp=g=>Date.parse(g.time)||0;
  function sorted(rows){return [...rows].sort((a,b)=>stamp(b)-stamp(a));}
  function bmkgRows(){const out=new Map();for(const key of ["bmkg_significant","bmkg_felt","bmkg_latest"])for(const g of items(key)){const old=out.get(g.id)||{};out.set(g.id,{...old,...Object.fromEntries(Object.entries(g).filter(([k,v])=>v!==null&&v!=="")),dataset:g.dataset});}return sorted([...out.values()]);}
  function bmkgState(){const f=[feed("bmkg_latest"),feed("bmkg_significant"),feed("bmkg_felt")];if(f.every(a=>a.state==="ok"))return {state:"ok"};if(f.some(a=>Array.isArray(a.data)))return {state:"stale",message:"Sebagian feed tidak mutakhir"};return f[0];}
  function dbRow(g){return {id:"local:"+g.id,source:g.sumber||"Arsip lokal",kind:"earthquake",title:g.lokasi||g.wilayah||"Gempa",time:g.waktu_utc&& !/(?:Z|[+-]\d\d:\d\d)$/i.test(g.waktu_utc)?g.waktu_utc+"Z":g.waktu_utc,magnitude:g.magnitudo,depth_km:g.kedalaman_km,lat:g.lat,lon:g.lon,tsunami:g.potensi_tsunami,felt:g.dirasakan,mag_type:g.tipe_mag};}
  function selectedRows(){switch($("map-source").value){case "usgs":return sorted(items("usgs"));case "magma":return sorted(items("magma_earthquake"));case "archive":return sorted(archiveRows);default:return bmkgRows();}}
  function distance(a,b){const r=Math.PI/180, dlat=(b.lat-a.lat)*r, dlon=(b.lon-a.lon)*r;const h=Math.sin(dlat/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin(dlon/2)**2;return 6371*2*Math.asin(Math.sqrt(Math.min(1,Math.max(0,h))));}
  function magColor(g){return g.magnitude==null?"#657674":g.magnitude>=6?"#bd4237":g.magnitude>=5?"#d67b26":g.magnitude>=4?"#b5a33e":"#278c82";}
  function depthColor(g){return g.depth_km==null?"#657674":g.depth_km<70?"#d67b26":g.depth_km<300?"#2b8b89":"#4b5fa9";}
  function markerFor(g,layer){const color=g.kind==="landslide"?"#956a39":($("map-color").value==="depth"?depthColor(g):magColor(g));const marker=L.circleMarker([g.lat,g.lon],{radius:g.kind==="landslide"?7:Math.min(15,Math.max(5,(Number(g.magnitude)||2)*1.8)),weight:1.4,color,fillColor:color,fillOpacity:.68}).addTo(layer);
    const div=document.createElement("div");div.className="geo-popup";div.innerHTML=`<strong>${esc(g.title)}</strong><br>${g.magnitude==null?"":`M ${num(g.magnitude)} · `}${g.depth_km==null?"":`${num(g.depth_km)} km<br>`}<small>${esc(g.source)} · ${esc(fmtTime(g.time))}</small><br>`;const b=document.createElement("button");b.type="button";b.className="geo-btn";b.textContent="Detail kejadian";b.addEventListener("click",()=>showDetail(g));div.append(b);marker.bindPopup(div);marker.on("popupopen", () => selectMapEvent(g.id));
    return marker;
  }
  function setMapView(view){
    document.querySelector(".geo-map-layout").dataset.view=view;
    document.querySelectorAll("[data-map-view]").forEach(button=>
      button.setAttribute("aria-pressed",String(button.dataset.mapView===view)));
    if(view==="map")map.invalidateSize({pan:false});
  }
  document.querySelectorAll("[data-map-view]").forEach(button=>
    button.addEventListener("click",()=>{
      if(button.dataset.mapView==="list" && pinMode) setPinMode(false);
      setMapView(button.dataset.mapView);
    }));
  compactMap.addEventListener("change",()=>map.invalidateSize({pan:false}));
  $("station-settings").addEventListener("click",()=>{
    $("map-settings").open=true;
    $("map-settings").querySelector("summary").focus({preventScroll:true});
  });

  function selectMapEvent(id){
    mapSelection=id;
    document.querySelectorAll("#terbaru .geo-event").forEach(button=>{
      if(button.dataset.event===id)button.setAttribute("aria-current","true");
      else button.removeAttribute("aria-current");
    });
  }

  function renderMap(){
    const src=$("map-source").value,min=Number($("map-mag").value),hours=Number($("map-time").value);
    const near=selected&&$("near-filter").checked,radius=Number($("near-radius").value);
    const allowed=g=>hasCoords(g)&&(!near||distance(selected,g)<=radius)&&
      (!hours||(stamp(g)>0&&Date.now()-stamp(g)<=hours*3600000&&stamp(g)<=Date.now()+300000));
    const visible=selectedRows().filter(g=>allowed(g)&&(!min||g.magnitude!=null&&g.magnitude>=min));
    const slides=$("layer-landslide").checked?sorted(items("magma_landslide")).filter(allowed):[];
    const combined=sorted([...visible,...slides]), ids=new Set(combined.map(g=>g.id));
    for(const [id,entry] of mapMarkers){
      if(!ids.has(id)){entry.layer.removeLayer(entry.marker);mapMarkers.delete(id);}
    }
    const color=$("map-color").value;
    for(const g of combined){
      const signature=JSON.stringify([color,g]), old=mapMarkers.get(g.id);
      if(old?.signature===signature)continue;
      const popupOpen=old?.marker.isPopupOpen(), focusInPopup=old?.marker.getPopup()
        .getElement()?.contains(document.activeElement);
      if(old)old.layer.removeLayer(old.marker);
      const layer=g.kind==="landslide"?landslideLayer:quakeLayer, marker=markerFor(g,layer);
      mapMarkers.set(g.id,{marker,layer,signature,event:g});
      if(popupOpen){
        const popup=marker.getPopup();
        popup.options.autoPan=false;
        marker.openPopup();
        popup.options.autoPan=true;
        if(focusInPopup)popup.getElement()?.querySelector("button")?.focus({preventScroll:true});
      }
    }
    const source=$("map-source").selectedOptions[0].textContent;
    const period=$("map-time").selectedOptions[0].textContent;
    const stat=src==="bmkg"?bmkgState():src==="archive"?{state:"ok",message:"Halaman arsip saat ini"}:
      feed(src==="usgs"?src:"magma_earthquake");
    const quakeCount=["ok","stale"].includes(stat.state)?`${count(visible.length)} gempa`:stateText(stat);
    const slideStat=feed("magma_landslide");
    const slideCount=!$("layer-landslide").checked?"":` · ${Array.isArray(slideStat.data)?count(slides.length)+" gerakan tanah":"Gerakan tanah belum tersedia"}`;
    const filters=[period];
    if(min)filters.push(`M ≥ ${min}`);
    if(near)filters.push(`Radius ${radius} km`);
    set("map-count",`${source} · ${filters.join(" · ")} · ${quakeCount}${slideCount}`);
    set("map-list-note",src==="archive"?"Halaman arsip saat ini":stateText(stat));
    renderMapList(combined,stat);
    const legend=color==="depth"?[["#d67b26","< 70 km"],["#2b8b89","70–299 km"],["#4b5fa9","≥ 300 km"]]:
      [["#278c82","M < 4"],["#b5a33e","M 4–4,9"],["#d67b26","M 5–5,9"],["#bd4237","M ≥ 6"]];
    const html=[...legend,["#657674","Tidak diketahui"],["#956a39","Gerakan tanah"],
      ...($("layer-stations").checked?[["#5865a7","Stasiun (metadata)"]]:[])]
      .map(([value,label])=>`<span><i style="background:${value}"></i>${esc(label)}</span>`).join("");
    if($("map-legend").innerHTML!==html)$("map-legend").innerHTML=html;
    renderNearby(combined);
  }

  function renderMapList(events,stat){
    const list=$("terbaru"), scroll=list.scrollTop;
    const focused=list.contains(document.activeElement)?document.activeElement.dataset.event:null;
    const buttons=new Map([...list.querySelectorAll(".geo-event")].map(button=>[button.dataset.event,button]));
    const rows=events.slice(0,60);
    if(!rows.length){
      const text=stat.state==="ok"?"Tidak ada kejadian sesuai filter.":stateText(stat)+". Data kejadian belum tersedia.";
      if(list.textContent!==text)list.innerHTML=empty(text);
    }else{
      list.querySelector(".geo-empty")?.remove();
      for(const [i,g] of rows.entries()){
        const btn=buttons.get(g.id)||document.createElement("button");
        if(!btn.dataset.event){
          btn.type="button";
          btn.className="geo-event";
          btn.dataset.event=g.id;
          btn.addEventListener("click",()=>{
            const entry=mapMarkers.get(g.id);
            if(entry)focusEvent(entry.event);
          });
        }
        const badge=g.kind==="landslide"?"GT":g.magnitude==null?"—":num(g.magnitude);
        const details=g.depth_km!=null?" · "+num(g.depth_km)+" km":"";
        const proximity=selected?" · "+num(distance(selected,g),0)+" km dari titik":"";
        const text=`<span class="geo-event-mag" style="border-inline-start:3px solid ${g.kind==="landslide"?"#956a39":magColor(g)}">${badge}</span><span><strong>${esc(g.title)}</strong><small>${esc(fmtTime(g.time))}</small><small>${esc(g.source)}${details}${proximity}</small></span>`;
        if(btn.dataset.content!==text){btn.innerHTML=text;btn.dataset.content=text;}
        if(list.children[i]!==btn)list.insertBefore(btn,list.children[i]||null);
      }
      while(list.children.length>rows.length)list.lastElementChild.remove();
      if(events.length>60)list.insertAdjacentHTML("beforeend",empty("60 hasil terbaru ditampilkan. Hasil lainnya tersedia di peta."));
    }
    selectMapEvent(mapMarkers.has(mapSelection)?mapSelection:null);
    list.scrollTop=scroll;
    if(focused && document.activeElement.dataset.event!==focused){
      const replacement=buttons.get(focused);
      (replacement?.isConnected?replacement:$("map-list-title")).focus({preventScroll:true});
    }
  }

  function focusEvent(g){
    selectMapEvent(g.id);
    if(compactMap.matches||!hasCoords(g)){showDetail(g);return;}
    map.setView([g.lat,g.lon],Math.max(8,map.getZoom()));
    mapMarkers.get(g.id)?.marker.openPopup();
    $("peta").scrollIntoView({block:"start"});
  }
  ["map-source","map-mag","map-time","map-color","layer-landslide","near-filter"].forEach(id=>$(id).addEventListener("change",renderMap));
  $("map-reset").addEventListener("click",()=>RT.map.fitIndonesia(map));
  function setPinMode(active) {
    pinMode = active;
    $("map-pin").setAttribute("aria-pressed", String(active));
    $("map-pin-tools").hidden = !active;
    map.getContainer().dataset.picking = String(active);
    if (active) {
      gpsRequest++;
      setMapView("map");
      map.getContainer().focus();
    }
  }
  function choosePoint({lat, lng}) {
    if (!setPoint({lat, lon: lng}, "Pin manual")) return;
    const target = $("lookup-zone").disabled ? $("map-pin") : $("lookup-zone");
    target.focus();
  }
  $("map-pin").addEventListener("click", () => setPinMode(!pinMode));
  $("map-center").addEventListener("click", () => choosePoint(map.getCenter()));
  $("map-panel").addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !pinMode) return;
    setPinMode(false);
    $("map-pin").focus();
  });
  map.on("click", ({latlng}) => { if (pinMode) choosePoint(latlng); });

  function updateZoneControls() {
    const available = snapshot?.lookup_available && !browserOffline;
    const button = $("lookup-zone");
    const busy = selected !== null && checkingPoint === selected;
    button.disabled = !selected || !available;
    if (busy) {
      button.setAttribute("aria-busy", "true");
      button.setAttribute("aria-disabled", "true");
    } else {
      button.removeAttribute("aria-busy");
      button.removeAttribute("aria-disabled");
    }
    set("zone-availability", browserOffline ? "Pemeriksaan zona memerlukan koneksi ke Rutantara."
      : snapshot && !available ? "Layanan pemeriksaan zona belum tersedia." : "");
  }

  function setPoint(p, label, accuracy = null) {
    if (!hasCoords(p)) {
      RT.fmt.toast("Lokasi di luar cakupan peta Indonesia.", "peringatan");
      return false;
    }
    lookupSeq++;
    setPinMode(false);
    setMapView("map");
    selected = {...p, label, accuracy};
    locationLayer.clearLayers();
    userMarker = L.marker([p.lat, p.lon], {draggable:true}).addTo(locationLayer).bindPopup("Titik pilihan — bukan titik aman");
    userMarker.on("dragend", () => {
      const {lat, lng} = userMarker.getLatLng();
      if (!setPoint({lat, lon: lng}, "Pin manual")) userMarker.setLatLng([selected.lat, selected.lon]);
    });
    if (accuracy != null) L.circle([p.lat, p.lon], {radius:accuracy,color:"#2b76b9",weight:1,fillOpacity:.12}).addTo(locationLayer);
    drawRadius();
    const precision = accuracy == null ? "" : ` · akurasi ±${Math.round(accuracy)} m`;
    set("location-label", `${label} · ${p.lat.toFixed(4)}, ${p.lon.toFixed(4)}${precision}. Jarak ke kejadian dihitung dengan garis lurus dan tidak mengukur risiko.`);
    $("clear-location").disabled = false;
    $("lookup-results").hidden = true;
    updateZoneControls();
    renderMap();
    return true;
  }
  function drawRadius(){if(!selected)return;if(nearCircle)locationLayer.removeLayer(nearCircle);nearCircle=L.circle([selected.lat,selected.lon],{radius:Number($("near-radius").value)*1000,color:"#267d78",weight:1.4,dashArray:"5 5",fillOpacity:.025,interactive:false}).addTo(locationLayer);}
  $("near-radius").addEventListener("change",()=>{drawRadius();renderMap();});
  $("map-gps").addEventListener("click", () => {
    const button = $("map-gps");
    if (button.hasAttribute("aria-busy")) return;
    const denied = () => RT.fmt.toast("Lokasi tidak tersedia atau izin ditolak. Pilih titik di peta.", "peringatan");
    if (!navigator.geolocation) { denied(); return; }
    const request = ++gpsRequest;
    const finish = RT.ui.pending(button, {keepFocus:true});
    navigator.geolocation.getCurrentPosition(({coords}) => {
      finish();
      if (request !== gpsRequest) return;
      if (setPoint({lat:coords.latitude,lon:coords.longitude}, "GPS perangkat", coords.accuracy)) {
        map.setView([selected.lat, selected.lon], 10);
      }
    }, () => {
      finish();
      if (request !== gpsRequest) return;
      denied();
    }, {enableHighAccuracy:true,timeout:10000,maximumAge:0});
  });
  $("clear-location").addEventListener("click", () => {
    lookupSeq++;
    gpsRequest++;
    selected = null;
    locationLayer.clearLayers();
    nearCircle = null;
    $("near-filter").checked = false;
    $("lookup-results").hidden = true;
    $("clear-location").disabled = true;
    set("location-label", pointHint);
    updateZoneControls();
    renderMap();
    $("map-pin").focus();
  });
  function renderNearby(events) {
    const out = $("near-results");
    if (!selected) {
      if (nearbySignature !== null) out.innerHTML = empty("Belum ada titik yang dipilih.");
      nearbySignature = null;
      return;
    }
    const radius = Number($("near-radius").value);
    const matches = events.map(event => ({event, distance:distance(selected, event)}))
      .filter(row => row.distance <= radius).sort((a, b) => a.distance - b.distance);
    const shown = matches.slice(0, 4);
    const signature = JSON.stringify([radius, matches.length, shown]);
    if (signature === nearbySignature) return;
    nearbySignature = signature;
    const focused = out.contains(document.activeElement) ? document.activeElement.dataset.nearId : null;
    out.innerHTML = `<p class="geo-muted">${matches.length} kejadian dalam ${radius} km sesuai filter. Data kosong tidak berarti aman.</p>`;
    for (const {event, distance:km} of shown) {
      const row = document.createElement("div");
      row.className = "geo-list-item";
      row.innerHTML = `<strong>${esc(event.title)}</strong><small class="geo-muted">${esc(event.source)} · ${num(km)} km · ${esc(fmtTime(event.time))}</small>`;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "geo-btn";
      button.textContent = "Detail";
      button.dataset.nearId = event.id;
      button.addEventListener("click", () => showDetail(event));
      row.append(button);
      out.append(row);
    }
    if (focused) {
      const current = [...out.querySelectorAll("button")].find(button => button.dataset.nearId === focused);
      (current || $("near-radius")).focus({preventScroll:true});
    }
  }
  $("lookup-zone").addEventListener("click", () => {
    if (!selected || $("lookup-zone").disabled || checkingPoint === selected) return;
    confirmedPoint = selected;
    set("zone-dialog-copy", `Rutantara akan mengirim titik ${selected.lat.toFixed(4)}, ${selected.lon.toFixed(4)} ke layanan geospasial MAGMA/PVMBG untuk memeriksa zona.`);
    zoneDialog.showModal();
  });
  zoneDialog.querySelector("form").addEventListener("submit", async (event) => {
    if (event.submitter?.value !== "send") return;
    event.preventDefault();
    zoneDialog.close();
    const point = confirmedPoint;
    if (!point || point !== selected || $("lookup-zone").disabled) return;
    checkingPoint = point;
    updateZoneControls();
    const seq = ++lookupSeq;
    const box = $("lookup-results");
    box.hidden = false;
    box.textContent = "Memeriksa zona…";
    try {
      const result = await api("/geohazard/lookup", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({lat:point.lat,lon:point.lon})
      });
      if (seq !== lookupSeq) return;
      box.innerHTML = `<p><strong>PVMBG / MAGMA</strong> · ${esc(result.message)}</p>` +
        (result.data || []).map(row => `<p><strong>${esc(row.title)}</strong>${row.status ? `<br><small>${esc(row.status)}</small>` : ""}${row.description ? `<br>${esc(row.description)}` : ""}</p>`).join("");
    } catch (error) {
      if (seq === lookupSeq) box.textContent = "Cek zona gagal: " + error.message;
    } finally {
      if (checkingPoint === point) checkingPoint = null;
      updateZoneControls();
    }
  });
  let wmsSignature=null;
  function renderWms(){const el=$("wms-layers"),defs=snapshot?.wms_layers||[],sig=JSON.stringify(defs);if(sig===wmsSignature)return;wmsSignature=sig;const old=new Set([...wms].filter(([id,l])=>map.hasLayer(l)).map(([id])=>id));for(const l of wms.values())map.removeLayer(l);wms.clear();el.replaceChildren();if(!defs.length){el.innerHTML='<span class="geo-muted">WMS belum dikonfigurasi</span>';return;}for(const def of defs){if(!/^[a-z0-9_-]{1,40}$/.test(def.id))continue;const layer=L.tileLayer(`${RT.API_BASE}/geohazard/wms/${def.id}/{z}/{x}/{y}.png`,{maxZoom:18,opacity:.5,attribution:"PVMBG / MAGMA"});let failed=false;layer.on("tileerror",()=>{if(!failed){failed=true;RT.fmt.toast("Layer "+def.label+" gagal dimuat; bukan berarti zona tidak ada.","peringatan");}});wms.set(def.id,layer);const label=document.createElement("label");label.className="geo-check";const cb=document.createElement("input");cb.type="checkbox";cb.checked=old.has(def.id);label.append(cb,document.createTextNode(def.label));cb.addEventListener("change",()=>{if(cb.checked)layer.addTo(map);else map.removeLayer(layer);});if(cb.checked)layer.addTo(map);el.append(label);}}
  function renderOverview(){const latest=items("bmkg_latest")[0],lf=feed("bmkg_latest"),u=feed("usgs"),us=items("usgs"),felt=feed("bmkg_felt"),eq=feed("magma_earthquake"),ls=feed("magma_landslide");set("hero-mag",latest?"M "+num(latest.magnitude):"—");set("hero-location",latest?.title||(lf.state==="loading"?"Memuat data BMKG…":"Data terbaru belum tersedia"));set("hero-time",latest?`${fmtTime(latest.time)} · ${num(latest.depth_km)} km`:lf.state==="loading"?"Waktu dan kedalaman menyusul":"Periksa sumber resmi BMKG");set("hero-state",sourceNote(lf));$("hero-potensi").hidden=!latest?.tsunami;set("hero-potensi",latest?.tsunami?"Informasi BMKG: "+latest.tsunami:"");
    const now=Date.now(),recent=us.filter(g=>stamp(g)>0&&now-stamp(g)<=86400000&&stamp(g)<=now);set("kpi-quakes",Array.isArray(u.data)?count(recent.length):"—");set("kpi-max",us.length?"M "+num(Math.max(...us.map(g=>g.magnitude))):"—");set("kpi-quakes-note",sourceNote(u));set("kpi-max-note",sourceNote(u));set("kpi-felt",Array.isArray(felt.data)?count(felt.data.length):"—");set("kpi-felt-note",sourceNote(felt));const available=[reportSource("magma_earthquake"),reportSource("magma_landslide")].filter(r=>Array.isArray(r.f.data));set("kpi-magma",available.length?count(available.reduce((a,r)=>a+r.f.data.length,0)):"—");set("kpi-magma-note",available.some(r=>r.f.state==="archive")?"Termasuk referensi historis · bukan feed live":available.some(r=>r.name.startsWith("pvmbg_web_"))?"Termasuk arsip web Badan Geologi":available.length?"Laporan MAGMA tersedia sebagian / penuh":"Perlu konfigurasi / koneksi");
  }
  function renderSources(){const el=$("source-list");el.innerHTML=Object.entries(feeds).map(([name,label])=>{const f=feed(name);return `<div class="geo-source-row"><div><strong>${esc(label)}</strong><p>${esc(f.fetched_at?"Diambil "+fmtTime(f.fetched_at):f.state==="archive"?"Referensi historis, bukan pengambilan live":"Belum ada waktu pengambilan")}${Array.isArray(f.data)?" · "+count(f.data.length)+" entri":""}</p>${f.message?`<p>${esc(f.message)}</p>`:""}</div><span class="geo-status" data-state="${esc(f.state)}">${esc(stateText(f))}</span></div>`;}).join("");}
  function drawCharts(){const f=feed("usgs"),rows=items("usgs"),isData=Array.isArray(f.data);$("download-usgs").disabled=!rows.length;set("trend-note",`7 hari bergulir · hari awal/akhir parsial (UTC) · ${sourceNote(f)}`);for(const key of ["trend","depth","mag"]){if(charts[key]){charts[key].destroy();delete charts[key];}$(key+"-empty").hidden=isData&&rows.length>0&&typeof Chart!=="undefined";$(key+"-empty").textContent=!isData?stateText(f):!rows.length?"Tidak ada kejadian dalam sampel":"Pustaka grafik tidak tersedia";}
    if(!isData||!rows.length||typeof Chart==="undefined")return;
    const css=getComputedStyle(document.body),ink=css.getPropertyValue("--geo-muted").trim(),grid=css.getPropertyValue("--geo-line").trim(),teal="#268b78";
    const dates=new Map();const end=new Date(f.fetched_at||Date.now());for(let i=7;i>=0;i--){const d=new Date(end);d.setUTCDate(d.getUTCDate()-i);dates.set(d.toISOString().slice(0,10),0);}for(const g of rows){const d=g.time?.slice(0,10);if(dates.has(d))dates.set(d,dates.get(d)+1);}
    const bands=[0,0,0,0,0];for(const g of rows){const m=g.magnitude;bands[m>=6?4:m>=5?3:m>=4?2:m>=3?1:0]++;}
    const base=()=>({responsive:true,maintainAspectRatio:false,animation:false,plugins:{legend:{display:false}},scales:{x:{ticks:{color:ink,maxRotation:0},grid:{display:false}},y:{ticks:{color:ink},grid:{color:grid},beginAtZero:true}}});
    const bar=(id,labels,data,colors)=>{charts[id]=new Chart($(id+"-chart"),{type:"bar",data:{labels,datasets:[{data,backgroundColor:colors,borderRadius:4,maxBarThickness:32}]},options:base()});};
    bar("trend",[...dates.keys()].map(d=>d.slice(5)),[...dates.values()],teal);bar("mag",["2,5–2,9","3–3,9","4–4,9","5–5,9","≥6"],bands,["#278c82","#278c82","#b5a33e","#d67b26","#bd4237"]);
    const opt=base();opt.scales.x.title={display:true,text:"Kedalaman (km)",color:ink};opt.scales.y.title={display:true,text:"Magnitudo",color:ink};opt.scales.y.beginAtZero=false;opt.plugins.tooltip={callbacks:{label:ctx=>`M ${num(ctx.raw.y)} · ${num(ctx.raw.x)} km`}};charts.depth=new Chart($("depth-chart"),{type:"scatter",data:{datasets:[{data:rows.filter(g=>g.depth_km!=null&&g.magnitude!=null).map(g=>({x:g.depth_km,y:g.magnitude})),backgroundColor:"#278c8280",pointRadius:3}]},options:opt});
  }
  function renderMedia(box, url, alt, unavailable, onLoad) {
    const status = document.createElement("p");
    status.className = "geo-media-state";
    status.setAttribute("role", "status");
    status.textContent = url ? "Memuat gambar…" : unavailable;
    box.replaceChildren(status);
    if (!url) return;

    const img = document.createElement("img");
    img.className = "geo-shake";
    img.loading = "lazy";
    img.alt = alt;
    img.addEventListener("load", () => {
      status.remove();
      if (box.contains(img)) onLoad?.();
    }, {once:true});
    img.addEventListener("error", () => {
      img.remove();
      status.textContent = unavailable;
    }, {once:true});
    img.src = url;
    box.append(img);
  }

  let shakeSignature;
  function renderShake() {
    const f = feed("bmkg_latest");
    const event = items("bmkg_latest")[0];
    const name = event?.shakemap;
    const valid = typeof name === "string" && name.length <= 100 && /^[-\w]+(?:\.[-\w]+)*\.jpg$/i.test(name);
    $("shake-event").hidden = !event;
    if (event) {
      set("shake-title", event.title);
      set("shake-time", [
        "Kejadian " + fmtTime(event.time),
        event.magnitude != null ? "M " + num(event.magnitude) : "",
        event.depth_km != null ? num(event.depth_km) + " km" : "",
        f.state === "stale" ? "Data tersimpan" : "",
      ].filter(Boolean).join(" · "));
    }
    const message = f.state === "loading" ? "Memuat data BMKG…"
      : event ? "BMKG belum menyediakan peta guncangan untuk kejadian ini." : "Data gempa BMKG belum tersedia.";
    const signature = JSON.stringify([name, event?.title, valid ? browserOffline : message]);
    if (signature === shakeSignature) return;
    shakeSignature = signature;
    const original = $("shake-original");
    original.hidden = true;
    const file = valid ? encodeURIComponent(name) : "";
    const url = file && !browserOffline ? RT.API_BASE + "/geohazard/shakemap/" + file : "";
    const unavailable = valid ? "Gambar ShakeMap BMKG tidak dapat dimuat." : message;
    renderMedia($("shake-media"), url, "Peta guncangan BMKG: " + (event?.title || ""), unavailable, () => {
      original.href = url;
      original.hidden = false;
    });
  }

  let seismicEntries = [], seismicSignature;
  function renderSeismicStation() {
    const entry = seismicEntries.find(item => item.id === $("seismic-station").value);
    const f = feed("magma_seismic");
    const original = $("seismic-original");
    const image = safeLink(entry?.image_url);
    const href = image || safeLink(entry?.url);
    original.hidden = !href;
    if (href) {
      original.href = href;
      original.textContent = image ? "Buka gambar PVMBG ↗" : "Buka sumber PVMBG ↗";
    }
    $("seismic-detail").hidden = !entry;
    if (entry) {
      const recorded = entry.time && Number.isFinite(Date.parse(entry.time));
      set("seismic-title", entry.title || "Stasiun PVMBG");
      set("seismic-time", [
        entry.station ? "Stasiun " + entry.station : "",
        recorded ? "Rekaman " + fmtTime(entry.time) : "Waktu rekaman tidak tercantum",
        f.state === "stale" ? "Daftar tersimpan" : "",
      ].filter(Boolean).join(" · "));
    }
    const message = entry ? "Gambar dari stasiun ini tidak dapat dimuat."
      : f.state === "loading" ? "Memuat data PVMBG…" : "Daftar stasiun belum tersedia.";
    const url = !browserOffline && /^[a-f0-9]{32}$/.test(entry?.media_id || "")
      ? RT.API_BASE + "/geohazard/seismic/media/" + entry.media_id : "";
    renderMedia($("seismic-media"), url, "Gambar PVMBG: " + (entry?.title || ""), message);
  }

  function renderSeismic() {
    const f = feed("magma_seismic");
    const entries = items("magma_seismic");
    const signature = JSON.stringify([entries, browserOffline, f.state]);
    if (seismicSignature === signature) return;
    seismicSignature = signature;
    seismicEntries = entries;
    const select = $("seismic-station");
    const previous = select.value;
    select.replaceChildren(...entries.map(entry =>
      new Option([entry.title, entry.station].filter(Boolean).join(" · "), entry.id)
    ));
    if (entries.some(entry => entry.id === previous)) select.value = previous;
    $("seismic-picker").hidden = !entries.length;
    renderSeismicStation();
  }
  $("seismic-station").addEventListener("change", renderSeismicStation);

  function reportText(value) {
    const text = String(value ?? "").trim();
    if (!/<[a-z!/]|&(?:#\w+|[a-z]+);/i.test(text)) return text;
    const template = document.createElement("template");
    template.innerHTML = text;
    const content = template.content;
    content.querySelectorAll("script,style,template").forEach(node => node.remove());
    content.querySelectorAll("br").forEach(node => node.replaceWith("\n"));
    content.querySelectorAll("p,div,li,tr,h1,h2,h3,h4").forEach(node => node.append("\n"));
    return content.textContent.split("\n").map(line => line.replace(/\s+/g, " ").trim()).filter(Boolean).join("\n");
  }

  const reportDate=g=>g.report_date||g.time?.slice(0,10)||"";
  const reportTime=g=>g.report_date?`${g.date_label||"Tanggal laporan"}: ${g.report_date}`:fmtTime(g.time);
  function renderReports(){
    const source=reportSource(reportTab), f=source.f, all=items(source.name), q=$("report-search").value.trim().toLowerCase(),start=$("report-start").value,end=$("report-end").value;
    const validRange=!start||!end||start<=end;
    const local=validRange&&!browserOffline&&reportArchive;
    const rows=local?local.data:validRange?[...all].sort((a,b)=>reportDate(b).localeCompare(reportDate(a))).filter(g=>(!q||[g.title,g.location,g.description,g.instruction].join(" ").toLowerCase().includes(q))&&(!start||reportDate(g)&&reportDate(g)>=start)&&(!end||reportDate(g)&&reportDate(g)<=end)):[];
    const origin=source.name.startsWith("pvmbg_web_")?"Badan Geologi (arsip web)":"MAGMA";
    const sync = source.primary || f;
    const archiveStatus = [
      "Arsip lokal MAGMA", count(local?.total || 0) + " laporan",
      sync.fetched_at ? "Pembaruan sumber " + fmtTime(sync.fetched_at) : "",
      sync.state !== "ok" ? "Sumber MAGMA: " + stateText(sync).toLowerCase() : "",
      local?.backfill_complete === false ? "Impor riwayat belum selesai" : "",
    ].filter(Boolean).join(" · ");
    const fallbackStatus = [
      origin, count(rows.length) + " laporan", sourceNote(f),
      source.primary ? "Sumber MAGMA: " + stateText(source.primary).toLowerCase() : "",
    ].filter(Boolean).join(" · ");
    const pending = reportLoading || f.state === "loading";
    let emptyNotice = "Belum ada laporan dari sumber ini.";
    if (!validRange) emptyNotice = "Tanggal akhir harus sama dengan atau sesudah tanggal mulai.";
    else if (pending && !local) emptyNotice = "Memuat laporan…";
    else if (q || start || end) emptyNotice = "Tidak ada laporan yang sesuai dengan filter.";
    set("report-status", !validRange ? "Periksa rentang tanggal."
      : local ? archiveStatus : pending ? "Memuat laporan PVMBG…" : fallbackStatus);
    $("report-reset").hidden = !q && !start && !end;
    $("report-status").dataset.state=local?"archive":f.state;
    $("report-end").setAttribute("aria-invalid",String(!validRange));
    $("more-reports").hidden=local?rows.length>=local.total:rows.length<=reportLimit;
    $("more-reports").setAttribute("aria-disabled",String(reportLoading));
    $("more-reports").textContent=reportLoading?"Memuat laporan…":"Muat lebih banyak";
    const shown=local?rows:rows.slice(0,reportLimit);
    const signature=JSON.stringify([source.name,!!local,shown,emptyNotice]);
    if(renderedReports===signature)return;
    renderedReports=signature;
    const el=$("report-list");
    const focused=el.contains(document.activeElement)?document.activeElement.closest("article")?.dataset.reportId:null;
    el.replaceChildren();
    for(const g of shown){
      const card=document.createElement("article");card.className="geo-report";card.dataset.reportId=g.id;
      const title = g.kind === "earthquake"
        ? (g.title || "").replace(/^analisis geologi kejadian gempa bumi(?: di)?\s+/i, "") || g.title
        : g.title;
      const plain = reportText(g.description || g.impact || g.instruction).replace(/\n/g, " ");
      const excerpt = plain.length > 220 ? plain.slice(0, 221).replace(/\s+\S*$/, "") + "…" : plain;
      const category = g.historical_reference ? "Referensi historis" : g.notice_type || (g.kind === "landslide" ? "Gerakan tanah" : "");
      const date = g.report_date ? reportTime(g) : "Kejadian " + reportTime(g);
      card.innerHTML = `${category ? `<span class="geo-label">${esc(category)}</span>` : ""}
        <h3>${esc(title)}</h3>
        <p class="geo-report-meta">${esc(date)}${g.magnitude!=null?" · M "+num(g.magnitude):""}${g.status?" · "+esc(g.status):""}</p>
        ${excerpt ? `<p class="geo-report-excerpt">${esc(excerpt)}</p>` : ""}`;
      const u=safeLink(g.url);
      if(!local&&source.name.startsWith("pvmbg_web_")&&u){const a=document.createElement("a");a.className="geo-btn";a.href=u;a.target="_blank";a.rel="noopener noreferrer";a.textContent="Baca laporan resmi ↗";card.append(a);}
      else{const b=document.createElement("button");b.type="button";b.className="geo-btn";b.textContent="Baca laporan";b.addEventListener("click",()=>showDetail(g));card.append(b);}el.append(card);
    }
    if(!rows.length)el.innerHTML=empty(emptyNotice);
    if(focused){
      const replacement=[...el.children].find(card=>card.dataset.reportId===focused);
      (replacement?.querySelector("a,button")||$("report-search")).focus({preventScroll:true});
    }
  }
  function loadReportArchive(append=false){
    clearTimeout(reportTimer);
    $("report-error").hidden=true;
    const request=++reportRequest, kind=reportTab.slice("magma_".length);
    if(!append)reportArchive=null;
    const start=$("report-start").value,end=$("report-end").value,q=$("report-search").value.trim().slice(0,120);
    reportLoading=!!snapshot&&!browserOffline&&["earthquake","landslide","volcano"].includes(kind)&&(!start||!end||start<=end);
    renderReports();
    if(!reportLoading)return;
    const params=new URLSearchParams({limit:"6",offset:String(append?reportArchive.data.length:0)});
    if(start)params.set("start",start);
    if(end)params.set("end",end);
    if(q)params.set("q",q);
    reportTimer=setTimeout(async()=>{
      try{
        const result=await api(`/geohazard/magma/archive/${kind}?${params}`);
        if(request!==reportRequest||!result.available)return;
        reportArchive={...result,data:append?[...reportArchive.data,...result.data]:result.data};
      }catch{
        if(request===reportRequest){
          $("report-error").hidden=false;
          set("report-error","Arsip lokal gagal dimuat. Ubah filter atau coba lagi.");
        }
      }finally{
        if(request===reportRequest){reportLoading=false;renderReports();}
      }
    },append?0:220);
  }
  document.querySelectorAll("[data-report]").forEach(b=>b.addEventListener("click",()=>{
    reportTab=b.dataset.report;reportLimit=6;
    document.querySelectorAll("[data-report]").forEach(x=>{x.classList.toggle("active",x===b);x.setAttribute("aria-pressed",String(x===b));});
    loadReportArchive();
  }));
  const reportFilters = ["report-search","report-start","report-end"];
  reportFilters.forEach(id=>$(id).addEventListener("input",()=>{reportLimit=6;loadReportArchive();}));
  $("report-reset").addEventListener("click", () => {
    reportFilters.forEach(id => $(id).value = "");
    $("report-search").focus();
    reportLimit = 6;
    loadReportArchive();
  });
  $("more-reports").addEventListener("click",()=>{
    if(reportLoading)return;
    if(reportArchive&&!browserOffline)loadReportArchive(true);
    else{reportLimit+=6;renderReports();}
  });
  function detailCell(label,v){return v==null||v===""?"":`<div class="geo-detail-cell"><span>${esc(label)}</span><strong>${esc(v)}</strong></div>`;}
  function detailBody(g,extra=""){const body=$("event-detail");body.innerHTML=`<h2 id="event-title">${esc(g.title||"Detail kejadian")}</h2><p class="geo-muted">${esc(g.source)} · ${esc(reportTime(g))}</p>${extra}<div class="geo-detail-grid">${detailCell("Magnitudo",g.magnitude==null?null:"M "+num(g.magnitude))}${detailCell("Kedalaman",g.depth_km==null?null:num(g.depth_km)+" km")}${detailCell("Lintang / bujur",hasCoords(g)?g.lat+", "+g.lon:null)}${detailCell("Tipe magnitudo",g.mag_type)}${detailCell("MMI sumber",g.mmi)}${detailCell("Status sumber",g.reviewed||g.status)}${detailCell("Urgensi CAP",g.urgency)}${detailCell("Keparahan CAP",g.severity)}${detailCell("Kepastian CAP",g.certainty)}${detailCell("Tipe pesan",g.message_type)}${detailCell("Berlaku sejak",g.effective?fmtTime(g.effective):null)}${detailCell("Kedaluwarsa",g.expires?fmtTime(g.expires):null)}${Object.entries(g.parameters||{}).map(([k,v])=>detailCell(k.replaceAll("_"," "),v)).join("")}</div>${g.tsunami?`<p><strong>Informasi sumber (verbatim):</strong> ${esc(g.tsunami)}</p>`:""}${g.tsunami_flag?'<p>USGS menandai tsunami flag. Ini bukan konfirmasi atau peringatan tsunami; rujuk BMKG.</p>':""}${[["Dirasakan",g.felt],["Deskripsi",g.description],["Mekanisme",g.mechanism],["Dampak",g.impact],["Penyebab",g.cause],["Rekomendasi sumber",g.instruction]].filter(x=>x[1]).map(([title,v])=>`<p class="geo-event-copy"><strong>${esc(title)}</strong><br>${esc(reportText(v))}</p>`).join("")}<div class="geo-actions">${link(g.url,"Baca sumber resmi")}${link(g.image_url,"Lihat media resmi")}</div>`;
    if(hasCoords(g)){const b=document.createElement("button");b.className="geo-btn";b.textContent="Fokus koordinat";b.addEventListener("click",()=>{$("event-dialog").close();setMapView("map");map.setView([g.lat,g.lon],9);map.getContainer().focus({preventScroll:true});$("peta").scrollIntoView();});body.querySelector(".geo-actions").append(b);}if(g.areas?.length){const b=document.createElement("button");b.className="geo-btn";b.textContent="Tampilkan area CAP pada peta";b.addEventListener("click",()=>drawCap(g));body.querySelector(".geo-actions").append(b);}}
  async function showDetail(g){const seq=++detailSeq,dlg=$("event-dialog");set("detail-source",g.source||"DETAIL KEJADIAN");detailBody(g,g.key?"<p class='geo-muted'>Memuat dokumen CAP resmi…</p>":"");if(!dlg.open)dlg.showModal();if(!g.key){if(g.source==="USGS"&&/^usgs:[A-Za-z0-9_-]{1,80}$/.test(g.id||"")){const p=document.createElement("div");p.className="geo-v4-product";p.textContent="Memuat produk analisis USGS…";$("event-detail").append(p);try{const res=await api("/geohazard/usgs/detail/"+encodeURIComponent(g.id.slice(5)));if(seq!==detailSeq||!dlg.open)return;if(!res.data)throw new Error(res.message||stateText(res));p.innerHTML=`<strong>Produk analisis USGS</strong><p class="geo-muted">${esc(sourceNote(res))} · ${esc(res.data.note||"")}</p>`+(res.data.products||[]).map(x=>`<p>${esc(x.label)} · ${esc(x.source)} ${link(x.url,"Halaman kejadian USGS")}</p>`).join("");if(!res.data.products?.length)p.append(document.createTextNode("Tidak ada produk tambahan pada respons ini."));}catch(e){if(seq===detailSeq&&dlg.open)p.textContent="Produk USGS belum tersedia: "+e.message;}}return;}try{const r=await api("/geohazard/cap/"+g.key.split("/").map(encodeURIComponent).join("/"));if(seq!==detailSeq||!dlg.open)return;if(!r.data)throw new Error(r.message||stateText(r));const d=r.data;const note=`<p class="geo-muted">${esc(sourceNote(r))} · ${d.validity==="expired"?"Notifikasi sudah kedaluwarsa":d.validity==="not_expired"?"Belum melewati waktu kedaluwarsa (bukan bukti status terkini)":"Masa berlaku tidak diketahui"}. Area CAP bukan penetapan zona aman atau peringatan gempa/tsunami.</p>`;detailBody(d,note);}catch(e){if(seq===detailSeq&&dlg.open)detailBody(g,`<p class="geo-muted">Detail CAP gagal: ${esc(e.message)}</p>`);}}
  $("detail-close").addEventListener("click",()=>$("event-dialog").close());
  function drawCap(g){capLayer.clearLayers();const bounds=L.latLngBounds([]);const label=String(g.title||"Area CAP")+" · "+(g.validity==="expired"?"kedaluwarsa":"lihat masa berlaku");for(const a of g.areas){for(const polygon of a.polygons||[]){const points=polygon.map(([lon,lat])=>[lat,lon]);const l=L.polygon(points,{color:"#a66531",dashArray:"5 4",weight:2,fillOpacity:.17}).addTo(capLayer);const p=document.createElement("span");p.textContent=label;l.bindPopup(p);bounds.extend(l.getBounds());}for(const c of a.circles||[]){const l=L.circle([c.lat,c.lon],{radius:c.radius_km*1000,color:"#a66531",dashArray:"5 4",weight:2,fillOpacity:.12}).addTo(capLayer);const p=document.createElement("span");p.textContent=label;l.bindPopup(p);bounds.extend(l.getBounds());}}$("event-dialog").close();if(bounds.isValid()){setMapView("map");map.fitBounds(bounds,{padding:[25,25],maxZoom:11});$("peta").scrollIntoView({behavior:"smooth"});RT.fmt.toast("Area CAP ditampilkan sebagai konteks notifikasi, bukan zona aman.");}else RT.fmt.toast("Dokumen tidak memuat geometri yang valid.","peringatan");}
  $("clear-cap").addEventListener("click",()=>capLayer.clearLayers());
  // Historical catalog stays separate from external live feeds; original backend API retained.
  $("arsip-form").addEventListener("submit",e=>{e.preventDefault();const start=$("f-start").value,end=$("f-end").value,min=$("f-minmag").value,max=$("f-maxmag").value;if(start&&end&&start>end||min!==""&&max!==""&&Number(min)>Number(max)){const invalidDate=start&&end&&start>end;
    const field=$(invalidDate?"f-end":"f-maxmag");
    field.setAttribute("aria-invalid","true");
    field.setAttribute("aria-describedby","archive-error");
    $("archive-error").hidden=false;
    set("archive-error",invalidDate?"Tanggal akhir harus sesudah tanggal mulai.":"Magnitudo maksimum harus setidaknya sebesar nilai minimum.");
    field.focus();
    return;
  }
  $("archive-error").hidden=true;
  archiveParams=new URLSearchParams();if(start)archiveParams.set("start",start+"T00:00:00Z");if(end)archiveParams.set("end",end+"T23:59:59.999Z");if(min!=="")archiveParams.set("minMag",min);if(max!=="")archiveParams.set("maxMag",max);if($("f-wilayah").value)archiveParams.set("wilayah",$("f-wilayah").value);archivePage=1;loadArchive();});
  $("arsip-form").addEventListener("input",()=>{
    $("archive-error").hidden=true;
    $("arsip-form").querySelectorAll("[aria-invalid]").forEach(field=>{
      field.removeAttribute("aria-invalid");field.removeAttribute("aria-describedby");
    });
  });
  async function loadArchive(){if(!archiveParams)return;const seq=++archiveSeq;const params=new URLSearchParams(archiveParams);params.set("page",archivePage);params.set("size","25");const box=$("arsip-hasil");box.innerHTML=empty("Mencari katalog lokal…");$("archive-map").disabled=true;$("archive-prev").disabled=true;$("archive-next").disabled=true;$("export-csv").removeAttribute("href");$("export-csv").setAttribute("aria-disabled","true");try{const r=await api("/gempa?"+params);if(seq!==archiveSeq)return;archiveRows=(r.items||[]).map(dbRow);const total=Number(r.paginasi?.total||0);const pages=Math.max(1,Math.ceil(total/25));set("archive-page",`Halaman ${archivePage} / ${pages} · ${count(total)} hasil`);$("archive-prev").disabled=archivePage<=1;$("archive-next").disabled=archivePage>=pages;$("archive-map").disabled=!archiveRows.length;$("export-csv").href=RT.API_BASE+"/gempa/export.csv?"+archiveParams;$("export-csv").removeAttribute("aria-disabled");box.innerHTML=archiveRows.length?`<div class="geo-table-wrap"><table class="geo-table"><thead><tr><th>Waktu</th><th>M</th><th>Lokasi</th><th>Kedalaman</th><th>Sumber</th><th>Detail</th></tr></thead><tbody>${archiveRows.map((g,i)=>`<tr><td>${esc(fmtTime(g.time))}</td><td>${num(g.magnitude)}</td><td>${esc(g.title)}</td><td>${num(g.depth_km)} km</td><td>${esc(g.source)}</td><td><button type="button" class="geo-btn" data-archive="${i}">Lihat</button></td></tr>`).join("")}</tbody></table></div>`:empty("Tidak ada hasil untuk filter ini. Periksa apakah katalog telah diimpor.");box.querySelectorAll("[data-archive]").forEach(b=>b.addEventListener("click",()=>showDetail(archiveRows[Number(b.dataset.archive)])));if($("map-source").value==="archive")renderMap();}catch(e){if(seq!==archiveSeq)return;archiveRows=[];box.innerHTML=empty("Arsip gagal dimuat: "+e.message);set("archive-page","Halaman —");if($("map-source").value==="archive")renderMap();}}
  $("archive-prev").addEventListener("click",()=>{if(archivePage>1){archivePage--;loadArchive();}});$("archive-next").addEventListener("click",()=>{archivePage++;loadArchive();});$("archive-map").addEventListener("click",()=>{$("map-source").value="archive";setMapView("map");$("map-time").value="0";$("map-mag").value="0";renderMap();RT.map.fitIndonesia(map);$("peta").scrollIntoView({behavior:"smooth"});});
  // Spreadsheet-safe text fields. Numeric values retain numeric semantics.
  function csvCell(v){let s=String(v??"");if(typeof v==="string"&&/^[\s]*[=+\-@\t\r\n]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';}
  $("download-usgs").addEventListener("click",()=>{const f=feed("usgs"),columns=["id","time","lat","lon","magnitude","mag_type","depth_km","title","source"];const csv=[...[[...columns,"fetched_at","feed_state"]],...items("usgs").map(g=>[...columns.map(k=>g[k]),f.fetched_at,f.state])].map(row=>row.map(csvCell).join(",")).join("\r\n");const url=URL.createObjectURL(new Blob(["\ufeff",csv],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="rutantara-usgs-sample.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
  const checks=[...document.querySelectorAll("[data-check]")];let checked={};try{checked=JSON.parse(localStorage.getItem("rt_prepared_v3")||"{}")||{};}catch{}function updateChecks(){let n=0;for(const b of checks){checked[b.dataset.check]=b.checked;n+=Number(b.checked);}try{localStorage.setItem("rt_prepared_v3",JSON.stringify(checked));}catch{}set("check-progress",`${n} dari ${checks.length} disiapkan`);}for(const b of checks){b.checked=!!checked[b.dataset.check];b.addEventListener("change",updateChecks);}updateChecks();
  const evacSim=$("evac-sim"),simToggle=$("sim-toggle");
  const evacStart=[-0.952,100.352],evacEnd=[-0.898,100.432];
  // OSRM road geometry for this fixed demo trip, fetched once and simplified (no per-visit call to the public demo server).
  let evacPath=[[-0.9519,100.3524],[-0.9514,100.3602],[-0.9558,100.3605],[-0.9557,100.362],[-0.9545,100.3639],[-0.9513,100.3638],[-0.9506,100.368],[-0.9506,100.3716],[-0.9494,100.372],[-0.9448,100.3715],[-0.9431,100.3769],[-0.9431,100.3786],[-0.9363,100.3896],[-0.9326,100.4044],[-0.9302,100.4218],[-0.9292,100.4217],[-0.9281,100.4199],[-0.9277,100.4178],[-0.916,100.4181],[-0.9133,100.419],[-0.9044,100.4249],[-0.9027,100.4278],[-0.9007,100.4281],[-0.8989,100.4292],[-0.8979,100.429],[-0.8972,100.4298]];
  const evacMap=L.map(evacSim,{center:evacStart,zoom:14,zoomControl:false,scrollWheelZoom:false,dragging:false,doubleClickZoom:false,touchZoom:false,boxZoom:false,keyboard:false});
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:18,attribution:"&copy; OpenStreetMap"}).addTo(evacMap);
  const evacLine=L.polyline(evacPath,{color:"#0c6e5e",weight:5,opacity:.9,dashArray:"9 7",className:"geo-evac-route"}).addTo(evacMap);
  L.circleMarker(evacStart,{radius:7,color:"#b54708",weight:2,fillColor:"#ffe1a9",fillOpacity:1}).bindTooltip("Titik awal contoh",{permanent:true,direction:"bottom",className:"geo-evac-tip"}).addTo(evacMap);
  L.marker(evacEnd,{icon:L.divIcon({className:"geo-evac-safe-icon",html:"✓",iconSize:[24,24]})}).bindTooltip("Titik aman",{permanent:true,direction:"top",className:"geo-evac-tip"}).addTo(evacMap);
  const routeLabel=L.marker(evacPath[2],{icon:L.divIcon({className:"geo-evac-route-label",html:"Jalur evakuasi",iconSize:[96,18],iconAnchor:[48,9]})}).addTo(evacMap);
  const walker=L.circleMarker(evacStart,{radius:6,color:"#0c302c",weight:1.5,fillColor:"#ffffff",fillOpacity:1,className:"geo-evac-walker"}).addTo(evacMap);
  let seg=[],total=0,simPaused=false,simElapsed=0,simLast=performance.now();
  function setRoute(points){
    if(points.length<2)return;
    evacPath=points;seg=points.slice(1).map((p,i)=>Math.hypot(p[0]-points[i][0],p[1]-points[i][1]));total=seg.reduce((a,b)=>a+b,0);
    evacLine.setLatLngs(points);routeLabel.setLatLng(points[Math.floor(points.length/2)]);walker.setLatLng(points[0]);simElapsed=0;
    evacMap.fitBounds(L.latLngBounds(points),{padding:[34,34]});
  }
  function pointAt(t){let d=t*total;for(let i=0;i<seg.length;i++){if(d<=seg[i]){const f=seg[i]?d/seg[i]:0,a=evacPath[i],b=evacPath[i+1];return [a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f];}d-=seg[i];}return evacPath[evacPath.length-1];}
  setRoute(evacPath);
  let simFrame=0;
  function tick(now){if(simPaused){simFrame=0;return;}simElapsed+=now-simLast;simLast=now;walker.setLatLng(pointAt((simElapsed%7000)/7000));simFrame=requestAnimationFrame(tick);}
  function setSimPaused(value){simPaused=value;evacSim.classList.toggle("is-paused",value);simToggle.textContent=value?"Putar simulasi":"Jeda simulasi";simToggle.setAttribute("aria-pressed",String(value));if(!value&&!simFrame){simLast=performance.now();simFrame=requestAnimationFrame(tick);}}
  simToggle.addEventListener("click",()=>setSimPaused(!simPaused));
  setTimeout(()=>evacMap.invalidateSize(),200);
  window.addEventListener("resize",()=>evacMap.invalidateSize());
  if(matchMedia("(prefers-reduced-motion: reduce)").matches)setSimPaused(true);
  if(!simPaused)simFrame=requestAnimationFrame(tick);
  function renderStations(){const f=feed("stations"),q=$("station-search").value.trim().toLowerCase();renderState($("station-state"),f);const rows=items("stations").filter(g=>hasCoords(g)&&[g.id,g.title].join(" ").toLowerCase().includes(q));const el=$("station-results");el.replaceChildren();for(const g of rows.slice(0,stationLimit)){const div=document.createElement("div");div.className="geo-list-item";const copy=document.createElement("span");copy.innerHTML=`<strong>${esc(g.id)}</strong><br><small>${esc(g.title||"Metadata stasiun")} · ${num(g.elevation_m,0)} m</small>`;const b=document.createElement("button");b.type="button";b.className="geo-btn";b.textContent="Peta";b.onclick=()=>{$("layer-stations").checked=true;drawStations();setMapView("map");map.setView([g.lat,g.lon],9);map.getContainer().focus({preventScroll:true});$("peta").scrollIntoView();};div.append(copy,b);el.append(div);}if(!rows.length)el.innerHTML=empty(f.message||"Tidak ada stasiun sesuai pencarian.");$("station-more").hidden=rows.length<=stationLimit;drawStations();}
  function drawStations(){stationLayer.clearLayers();if(!$("layer-stations").checked){map.removeLayer(stationLayer);return;}for(const g of items("stations").filter(hasCoords)){const m=L.circleMarker([g.lat,g.lon],{radius:5,color:"#5865a7",fillColor:"#5865a7",fillOpacity:.75,weight:1.2}).addTo(stationLayer);const el=document.createElement("span");el.textContent=g.id+" · "+g.title+" (metadata, bukan status live)";m.bindPopup(el);}if(!map.hasLayer(stationLayer))stationLayer.addTo(map);}
  $("layer-stations").addEventListener("change",()=>{drawStations();renderMap();});$("station-search").addEventListener("input",()=>{stationLimit=12;renderStations();});$("station-more").addEventListener("click",()=>{stationLimit+=12;renderStations();});
  function renderCache(){const c=snapshot?.cache||{},p=c.persistent||{},m=c.counters||{};set("v4-cache-status",browserOffline?"Snapshot browser":p.state==="ok"?"Cache disk tersedia":p.state==="disabled"?"Cache disk nonaktif":"Cache disk belum tersedia");$("v4-cache-status").dataset.state=browserOffline?"stale":p.state==="ok"?"ok":"unavailable";$("v4-cache-metrics").innerHTML=[[p.entries,"Snapshot disk"],[m.memory_hits,"RAM hits"],[m.disk_hits,"Disk hits"],[m.stale_served,"Fallback dilayani"]].map(([v,label])=>`<div><strong>${v==null?"—":count(v)}</strong><small>${esc(label)}</small></div>`).join("");const a=snapshot?.magma_auth;const authLabels={login_ok:"Token tersedia",login_deferred:"Login menunggu batas upstream",login_configured:"Login dikonfigurasi",not_configured:"Belum dikonfigurasi",unavailable:"Login upstream tidak tersedia",auth_required:"Akses ditolak"};set("v4-auth",a?`MAGMA: ${authLabels[a.state]||a.state}${a.jwt_expires_at?" · JWT exp: "+fmtTime(a.jwt_expires_at):""}${a.issuer_expired_at?" · klaim issuer: "+a.issuer_expired_at:""}. Klaim bukan bukti token masih diterima.`:"Status autentikasi belum diketahui.");}
  $("compare-load").addEventListener("click",async()=>{const b=$("compare-load"),el=$("compare-results");b.disabled=true;el.textContent="Membandingkan katalog…";try{const r=await api("/geohazard/compare");const d=r.data;if(!d)throw new Error("Kedua feed harus memiliki data. "+Object.entries(r.feeds||{}).map(([k,v])=>k+": "+stateText(v)).join("; "));el.classList.remove("geo-empty");el.innerHTML=`<p class="geo-muted">${Object.entries(r.feeds||{}).map(([k,v])=>esc(k.toUpperCase()+": "+sourceNote(v))).join(" · ")}</p><div class="geo-v4-kpis"><div><strong>${count(d.left_count)}</strong><small>USGS</small></div><div><strong>${count(d.right_count)}</strong><small>BMKG</small></div><div><strong>${count(d.matched)}</strong><small>Pasangan kandidat</small></div><div><strong>${count(d.ambiguous_left)}</strong><small>Ambigu</small></div></div><div class="geo-table-wrap geo-v4-comparison"><table class="geo-table"><thead><tr><th>USGS / BMKG</th><th>Δt (s)</th><th>Δ lokasi (km)</th><th>ΔM</th><th>Δ kedalaman (km)</th></tr></thead><tbody>${(d.pairs||[]).map(p=>`<tr><td>${esc(p.left.title)}<br><small>${esc(p.right.title)}</small></td><td>${num(p.delta_seconds)}</td><td>${num(p.delta_km)}</td><td>${num(p.delta_magnitude,2)}</td><td>${num(p.delta_depth_km)}</td></tr>`).join("")}</tbody></table></div><p class="geo-muted">${esc(d.note)} Maksimum 100 pasangan ditampilkan.</p>`;}catch(e){el.classList.add("geo-empty");el.textContent=e.message;}finally{b.disabled=false;}});
  function render(){renderStations();renderCache();renderOverview();renderMap();renderSources();drawCharts();renderShake();renderSeismic();renderReports();updateZoneControls();}
  async function refresh(){if(loading)return;loading=true;const finish=RT.ui.pending($("refresh-data"),{keepFocus:true});if(!snapshot)set("dashboard-status","Memuat sumber…");try{const res=await api("/geohazard/dashboard");if(!res||!res.feeds||typeof res.feeds!=="object")throw new Error("Kontrak gateway tidak valid");snapshot=res;browserOffline=false;try{const publicSnapshot={feeds:res.feeds,generated_at:res.generated_at,coverage:res.coverage,lookup_available:false,wms_layers:[],cache:res.cache};const raw=JSON.stringify(publicSnapshot);if(raw.length<1500000)localStorage.setItem(SNAPSHOT_KEY,raw);}catch{}renderWms();const available=Object.values(res.feeds).filter(f=>f.state==="ok").length;set("dashboard-status",`${available} dari ${Object.keys(feeds).length} sumber mutakhir`);$("dashboard-status").dataset.state=available===Object.keys(feeds).length?"ok":available?"stale":"unavailable";}catch(e){browserOffline=true;set("dashboard-status",snapshot?"Gateway offline · snapshot sebelumnya":"Gateway tidak tersedia");$("dashboard-status").dataset.state="unavailable";}finally{loading=false;finish();render();if(!reportArchive&&!reportLoading&&!browserOffline)loadReportArchive();}}
  $("refresh-data").addEventListener("click",refresh);
  // Mark connectivity from actual requests, not from an arbitrary timer.
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh();});setInterval(()=>{if(!document.hidden)refresh();},60000);
  const observer=new MutationObserver(()=>drawCharts());observer.observe(document.documentElement,{attributes:true,attributeFilter:["class"]});
  render();refresh();
})();
