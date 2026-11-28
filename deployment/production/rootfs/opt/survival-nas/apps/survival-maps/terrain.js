(() => {
  'use strict';
  const bounds=[-45,-24,-40.7,-20.6];
  const tileURL=location.origin+'/topografia-rj/{z}/{x}/{y}.png';
  const attribution='Terrain Tiles / Mapzen / USGS SRTM, GMTED2010 / NOAA ETOPO1 · <a href="/assets/terrain-attribution.md" target="_blank" rel="noopener">Créditos e licenças</a>';
  let ready=false, dem=null, mode='streets', control, altitude, seq=0;
  const isRJ=item=>item?.id==='rio-de-janeiro';
  const inside=p=>p.lng>=bounds[0]&&p.lng<=bounds[2]&&p.lat>=bounds[1]&&p.lat<=bounds[3];
  async function prepare(){
    try {
      const r=await fetch('/topografia-rj/ready.json',{cache:'no-store'});
      if(!r.ok)return;
      const m=await r.json();
      ready=m.version===1&&m.tiles===3345&&m.maxzoom===12;
      if(ready&&window.mlcontour?.DemSource){
        dem=new window.mlcontour.DemSource({url:tileURL,encoding:'terrarium',maxzoom:12,worker:true,cacheSize:40,timeoutMs:15000});
        dem.setupMaplibre(maplibregl);
      }
    } catch(e){console.warn('Topografia:',e);}
  }
  function decorate(style,item,flavor){
    if(!ready||!isRJ(item)||mode==='streets')return style;
    const source={type:'raster-dem',tiles:[tileURL],tileSize:256,encoding:'terrarium',minzoom:0,maxzoom:12,bounds,attribution};
    style.sources.survivalHill={...source};
    const layers=[{id:'survival-hillshade',type:'hillshade',source:'survivalHill',paint:{'hillshade-exaggeration':0.55,'hillshade-shadow-color':'#3c302b','hillshade-highlight-color':'#ffffff'}}];
    const dark=flavor==='dark';
    if((mode==='topo'||mode==='3d')&&dem){
      style.sources.survivalContours={type:'vector',tiles:[dem.contourProtocolUrl({thresholds:{9:[200,1000],11:[100,500],13:[50,200],15:[25,100]},contourLayer:'contours',elevationKey:'ele',levelKey:'level'})],minzoom:9,maxzoom:15,bounds,attribution};
      layers.push({id:'survival-contour-lines',type:'line',source:'survivalContours','source-layer':'contours',paint:{'line-color':dark?'#dcb990':'#80502b','line-opacity':0.75,'line-width':['match',['get','level'],1,1.1,0.5]}});
      layers.push({id:'survival-contour-labels',type:'symbol',source:'survivalContours','source-layer':'contours',filter:['>', ['get','level'],0],layout:{'symbol-placement':'line','text-field':['concat',['to-string',['get','ele']],' m'],'text-size':10,'text-font':style.layers.find(l=>l.type==='symbol'&&Array.isArray(l.layout?.['text-font'])&&l.layout['text-font'].every(x=>typeof x==='string'))?.layout['text-font']||['Noto Sans Regular']},paint:{'text-color':dark?'#f8dfbc':'#684022','text-halo-color':dark?'#20252c':'#ffffff','text-halo-width':1}});
    }
    const i=style.layers.findIndex(l=>l.type==='symbol');
    style.layers.splice(i<0?style.layers.length:i,0,...layers);
    if(mode==='3d'){
      style.sources.survivalTerrain={...source};
      style.terrain={source:'survivalTerrain',exaggeration:1};
    }
    return style;
  }
  async function sample(p){
    const z=12,n=2**z;
    const x=(p.lng+180)/360*n;
    const y=(1-Math.asinh(Math.tan(p.lat*Math.PI/180))/Math.PI)/2*n;
    const url=tileURL.replace('{z}',z).replace('{x}',Math.floor(x)).replace('{y}',Math.floor(y));
    const r=await fetch(url);if(!r.ok)throw Error('Tile indisponível');
    const img=await createImageBitmap(await r.blob(),{colorSpaceConversion:'none'});
    try{const c=document.createElement('canvas');c.width=c.height=1;const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(img,Math.floor((x%1)*256),Math.floor((y%1)*256),1,1,0,0,1,1);const [R,G,B]=ctx.getImageData(0,0,1,1).data;return R*256+G+B/256-32768;}finally{img.close();}
  }
  function attach(map,region,theme,makeStyle,selected){
    control=document.createElement('select');control.setAttribute('aria-label','Camada do mapa');
    for(const [v,t] of [['streets','Mapa de ruas'],['shade','Relevo sombreado'],['topo','Topografia'],['3d','Terreno 3D']]) control.add(new Option(t,v));
    document.querySelector('header .controls').append(control);
    altitude=document.createElement('span');altitude.textContent=ready?'Altitude: clique no mapa':'Topografia: download pendente; atualize a página após concluir.';document.querySelector('footer').append(altitude);
    function sync(){control.disabled=!ready||!isRJ(selected());if(!isRJ(selected())){control.value='streets';mode='streets';if(map.getPitch()>0)map.setPitch(0);}altitude.textContent=!ready?'Topografia: aguarde o download e atualize a página.':!isRJ(selected())?'Topografia disponível no mapa RJ.':'Altitude: clique no mapa';}
    region.addEventListener('change',sync,true);map.on('style.load',sync);sync();
    control.addEventListener('change',()=>{mode=control.value;map.setStyle(makeStyle(selected(),theme.value),{diff:false});map.easeTo({pitch:mode==='3d'?55:0,duration:600});});
    map.on('click',async e=>{const id=++seq;if(!ready||!isRJ(selected())||!inside(e.lngLat))return;altitude.textContent='Consultando altitude…';try{const h=await sample(e.lngLat);if(id===seq&&isRJ(selected()))altitude.textContent=`Altitude aproximada: ${Math.round(h)} m`;}catch(err){if(id===seq)altitude.textContent='Altitude indisponível.';}});
    if(ready&&!dem){control.querySelector('[value=topo]').disabled=true;altitude.textContent='Curvas de nível indisponíveis; relevo e 3D disponíveis.';}
  }
  window.SurvivalTerrain={prepare,decorate,attach};
})();
