'use strict';
const $=id=>document.getElementById(id), view=$('view');
const palette=['#148b80','#8071bd','#e39a64','#639dc6','#a5b85b','#d66f91'];
const pages=[['overview','Обзор бизнеса','Выручка, прибыль и динамика торговой сети','M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z'],['weather','Метеорология','История погоды по пяти городам России','M12 2v3 M4.9 4.9l2 2 M2 12h3 M19 12h3 M17.1 6.9l2-2 M12 7a5 5 0 1 0 0 10a5 5 0 1 0 0-10'],['air_quality','Экология','Качество воздуха и концентрации загрязняющих веществ','M3 7h12a3 3 0 1 0-3-3 M3 12h17a2 2 0 1 1-2 2 M3 17h10a3 3 0 1 1-3 3'],['finance','Финансы','Валюты, драгоценные металлы и ключевая ставка','M3 20h18 M5 16l5-6 4 3 6-8 M15 5h5v5'],['news','Информационный фон','Тематические метаданные мировых СМИ · GDELT GKG','M4 3h13v17H4z M17 7h3v13h-3 M7 7h7 M7 11h7 M7 15h4'],['analytics','Аналитика связей','Исследование взаимосвязей бизнес- и внешних показателей','M3 3v18h18 M7 16h.1 M11 10h.1 M15 13h.1 M19 5h.1'],['report','Отчёты','Обогащённая витрина · SQL LEFT JOIN','M5 3h10l4 4v14H5z M14 3v5h5 M8 12h8 M8 16h8'],['monitor','Мониторинг','Состояние хранилища и полнота аналитических данных','M2 12h5l3-7 4 14 3-7h5']];
let meta, current='overview', seq=0, charts=[], page=1, allColumns=false, applied={}, settings={weather:'temperature_mean',air_quality:'european_aqi_mean',finance:'USD',metal:'XAU',x:'temperature_mean'};
const esc=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=(v,d=0)=>v==null?'—':Number(v).toLocaleString('ru-RU',{maximumFractionDigits:d});
const compact=v=>v==null?'—':Math.abs(v)>=1e9?num(v/1e9,2)+' млрд':Math.abs(v)>=1e6?num(v/1e6,2)+' млн':Math.abs(v)>=1e3?num(v/1e3,1)+' тыс.':num(v,2);
const cash=v=>compact(v)+' ₽';
const params=(extra={})=>({...applied,...extra});
function url(path,q={}){const u=new URL(path.replace(/^\//,''),document.baseURI);Object.entries(q).forEach(([k,v])=>{if(v!==''&&v!=null)u.searchParams.set(k,v)});return u;}
async function api(path,q={}){const res=await fetch(url(path,q),{headers:{Accept:'application/json'},cache:'no-store'});if(!res.ok)throw Error('HTTP '+res.status+' · '+path);return res.json();}
function panel(id,title,desc='',width='',height='',tag=''){return `<section class="panel ${width}"><div class="panel-head"><div><h2>${esc(title)}</h2><p>${esc(desc)}</p></div>${tag?`<span class="panel-tag">${esc(tag)}</span>`:''}</div><div class="chart ${height}" id="${id}"></div></section>`;}
function kpis(items){return `<div class="kpis">${items.map(([label,value,note,symbol])=>`<div class="kpi"><div class="k-label">${esc(label)}<span class="k-symbol">${esc(symbol)}</span></div><div class="k-value">${esc(value)}</div><div class="k-note">${esc(note)}</div></div>`).join('')}</div>`;}
function block(title,desc,body,width=''){return `<section class="panel ${width}"><div class="panel-head"><div><h2>${esc(title)}</h2><p>${esc(desc)}</p></div></div>${body}</section>`;}
function dispose(){charts.forEach(c=>c.dispose());charts=[];}
function chart(id,opt){const el=$(id);if(!el)return;if(!window.echarts){el.innerHTML='<div class="error">Библиотека ECharts недоступна. Проверьте подключение к CDN.</div>';return;}const c=echarts.init(el,null,{renderer:'canvas'});charts.push(c);c.setOption({color:palette,textStyle:{fontFamily:'Segoe UI, Arial',color:'#536c65'},animationDuration:350,...opt});}
window.addEventListener('resize',()=>charts.forEach(c=>c.resize()));
const axis={axisLabel:{color:'#718781'},axisLine:{lineStyle:{color:'#dce8e2'}},axisTick:{show:false}};
function timeChart(id,dates,series,unit='',zoom=true){chart(id,{tooltip:{trigger:'axis',confine:true,valueFormatter:v=>v==null?'Нет данных':num(v,3)+(unit?' '+unit:'')},legend:{type:'scroll',top:0,textStyle:{fontSize:11}},grid:{left:12,right:18,top:40,bottom:zoom?53:28,containLabel:true},xAxis:{type:'category',data:dates,boundaryGap:false,...axis,axisLabel:{formatter:v=>v.slice(5,10).split('-').reverse().join('.'),color:'#718781',hideOverlap:true}},yAxis:{type:'value',...axis,splitLine:{lineStyle:{color:'#edf2ef'}},axisLabel:{formatter:v=>compact(v)}},dataZoom:zoom?[{type:'inside'},{type:'slider',height:15,bottom:9,borderColor:'#dce8e2',fillerColor:'#b9e5d655',showDetail:false}]:[],series:series.map((s,i)=>({type:'line',showSymbol:false,smooth:false,connectNulls:false,lineStyle:{width:2.2},...s}))});}
function groupSeries(rows,key,value,dateKey='date',nameKey=key){const dates=[...new Set(rows.map(r=>r[dateKey]))].sort();const groups=[...new Set(rows.map(r=>r[key]))];return [dates,groups.map(g=>{const a=rows.filter(r=>r[key]===g),m=new Map(a.map(r=>[r[dateKey],r[value]]));return {name:a[0]?.[nameKey]??g,data:dates.map(d=>m.get(d)??null)};})];}
function bar(id,rows,label,value,unit=''){const a=[...rows].sort((a,b)=>(a[value]??0)-(b[value]??0));chart(id,{tooltip:{trigger:'axis',axisPointer:{type:'shadow'},confine:true,valueFormatter:v=>num(v,2)+' '+unit},grid:{left:8,right:28,top:8,bottom:8,containLabel:true},xAxis:{type:'value',...axis,axisLabel:{formatter:v=>compact(v)},splitLine:{lineStyle:{color:'#edf2ef'}}},yAxis:{type:'category',data:a.map(r=>r[label]),...axis},series:[{type:'bar',data:a.map((r,i)=>({value:r[value],itemStyle:{color:palette[i%palette.length],borderRadius:[0,6,6,0]}})),barMaxWidth:24}]});}
function qualityHTML(quality){const names={weather:'Погода',air_quality:'Качество воздуха',finance:'Финансовые данные',news:'Новости'};return `<div class="quality">${quality.map(q=>`<div><div class="quality-row"><span>${esc(names[q.source]??q.source)}</span><span>${num(q.percent,2)}${q.percent==null?'':'%'}</span></div><div class="track"><i class="${q.percent<100?'warn':''}" style="width:${Math.max(0,Math.min(100,Number(q.percent)||0))}%"></i></div><small style="color:var(--muted)">${num(q.available)} / ${num(q.total)} строк</small></div>`).join('')}</div>`;}
function showNotice(text){$('notice').hidden=!text;$('notice').textContent=text||'';}
function options(obj,val){return Object.entries(obj).map(([v,n])=>`<option value="${esc(v)}" ${v===val?'selected':''}>${esc(n)}</option>`).join('');}
function table(rows,cols,labels={}){return `<div class="table-wrap"><table><thead><tr>${cols.map(c=>`<th title="${esc(c)}">${esc(labels[c]??c)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${cols.map(c=>`<td class="${typeof r[c]==='number'?'num':''}">${esc(typeof r[c]==='number'?num(r[c],4):typeof r[c]==='boolean'?(r[c]?'Да':'Нет'):r[c])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;}
function valid(t){return t===seq;}
async function overview(t){const d=await api('api/overview',params());if(!valid(t))return;const k=d.kpi;view.innerHTML=kpis([['Выручка',cash(k.revenue),'Синтетические продажи','₽'],['Валовая прибыль',cash(k.profit),'Выручка − себестоимость','↗'],['Продано товаров',num(k.quantity),'Единиц за период','▤'],['Маржинальность',num(k.margin,2)+'%','Валовая прибыль / выручка','%']])+`<div class="layout">${panel('revenue','Динамика финансов','Ежедневная выручка и валовая прибыль','wide','tall','₽ / день')}${block('Качество данных','Полнота обогащения выбранных строк',qualityHTML(d.quality),'narrow')}${panel('cities','География продаж','Выручка по городам')}${panel('categories','Структура выручки','Категории товаров')}${panel('quantity','Динамика спроса','Количество проданных товаров','full')}</div><div class="note">Продажи сгенерированы для учебного проекта. Внешние показатели получены из реальных источников; связи не следует трактовать как реальные закономерности бизнеса.</div>`;
 timeChart('revenue',d.daily.map(r=>r.date),[{name:'Выручка',data:d.daily.map(r=>r.revenue),areaStyle:{opacity:.12}},{name:'Прибыль',data:d.daily.map(r=>r.profit)}],'₽');bar('cities',d.by_city,'city_name','revenue','₽');chart('categories',{tooltip:{trigger:'item',confine:true,formatter:p=>`${esc(p.name)}: ${cash(p.value)} (${num(p.percent,1)}%)`},legend:{bottom:0,type:'scroll',textStyle:{fontSize:10}},series:[{type:'pie',radius:['49%','72%'],center:['50%','44%'],label:{show:false},itemStyle:{borderColor:'#fff',borderWidth:3,borderRadius:6},data:d.by_category.map(r=>({name:r.category_name,value:r.revenue}))}]});timeChart('quantity',d.daily.map(r=>r.date),[{name:'Продано',data:d.daily.map(r=>r.quantity),type:'bar',barMaxWidth:12}],'шт.');if(d.stale)showNotice('Хранилище временно недоступно: показан последний успешно загруженный снимок.');}
const weatherMetrics={temperature_mean:'Средняя температура, °C',temperature_min:'Минимальная температура, °C',temperature_max:'Максимальная температура, °C',humidity_mean:'Влажность, %',precipitation_total:'Осадки, мм',wind_speed_mean:'Скорость ветра, км/ч',pressure_mean:'Давление, гПа',cloud_cover_mean:'Облачность, %'};
const airMetrics={european_aqi_mean:'Европейский AQI',european_aqi_max:'Максимальный AQI',pm2_5_mean:'PM2.5, мкг/м³',pm10_mean:'PM10, мкг/м³',nitrogen_dioxide_mean:'NO₂, мкг/м³',ozone_mean:'Озон, мкг/м³',carbon_monoxide_mean:'CO, мкг/м³',uv_index_max:'УФ-индекс'};
async function environment(t,kind){const d=await api('api/series/'+kind,params({resolution:'daily'}));if(!valid(t))return;const rows=d.data,m=kind==='weather'?weatherMetrics:airMetrics,key=settings[kind];const groups=Map.groupBy?Map.groupBy(rows,r=>r.city_name):rows.reduce((a,r)=>a.set(r.city_name,[...(a.get(r.city_name)||[]),r]),new Map());const avg=a=>{const v=a.filter(x=>x!=null&&Number.isFinite(x));return v.length?v.reduce((s,n)=>s+n,0)/v.length:null;};const stats=[...groups].map(([name,a])=>({name,mean:avg(a.map(r=>r[key])),days:a.length}));const n=rows.map(r=>r[key]).filter(v=>v!=null);view.innerHTML=kpis([['Наблюдения',num(rows.length),'Город × дата','▤'],['Города',num(groups.size),'В выбранном срезе','◎'],['Среднее',num(avg(n),2),m[key],'≈'],['Максимум',num(n.length?Math.max(...n):null,2),m[key],'↑']])+`<div class="toolbar"><label for="metric">Показатель</label><select class="control metric-select" id="metric">${options(m,key)}</select></div><div class="layout">${panel('envSeries',m[key],'Ежедневные значения по городам','wide','tall','Open-Meteo')}${panel('envCity','Сравнение городов','Среднее за выбранный период','narrow','tall')}${panel('envOther',kind==='weather'?'Осадки по городам':'PM2.5 по городам','Дополнительный показатель','full')}</div><div class="note">${kind==='weather'?'Почасовые исторические данные Open-Meteo агрегированы до календарного дня по московскому времени.':'Экологические показатели получены из атмосферной модели CAMS Global, а не с отдельных городских датчиков.'}</div>`;let [dates,s]=groupSeries(rows,'city',key,'date','city_name');timeChart('envSeries',dates,s);bar('envCity',stats,'name','mean');[dates,s]=groupSeries(rows,'city',kind==='weather'?'precipitation_total':'pm2_5_mean','date','city_name');timeChart('envOther',dates,s,kind==='weather'?'мм':'мкг/м³');$('metric').onchange=e=>{settings[kind]=e.target.value;render();};}
async function finance(t){const [f,m,k]=await Promise.all(['exchange_rates','metals','key_rate'].map(x=>api('api/series/'+x,params())));if(!valid(t))return;const last=(a,k,v)=>a.filter(r=>r[k]===v).at(-1);const currency=f.data.filter(r=>r.currency===settings.finance),metal=m.data.filter(r=>r.metal===settings.metal);const cl=currency.at(-1),ml=metal.at(-1),kl=k.data.at(-1);view.innerHTML=kpis([['USD / RUB',num(last(f.data,'currency','USD')?.rate_rub,4)+' ₽','За одну единицу','＄'],['EUR / RUB',num(last(f.data,'currency','EUR')?.rate_rub,4)+' ₽','За одну единицу','€'],['Золото',num(last(m.data,'metal','XAU')?.price_rub_per_gram,2)+' ₽/г','Учётная цена','◇'],['Ключевая ставка',num(kl?.key_rate,2)+'%','Последняя дата','%']])+`<div class="toolbar"><label for="fx">Валюта</label><select class="control" id="fx">${options({USD:'USD — доллар',EUR:'EUR — евро',CNY:'CNY — юань',GBP:'GBP — фунт',JPY:'JPY — иена'},settings.finance)}</select><label for="metal">Металл</label><select class="control" id="metal">${options({XAU:'Золото',XAG:'Серебро',XPT:'Платина',XPD:'Палладий'},settings.metal)}</select></div><div class="layout">${panel('fxChart','Курс '+settings.finance+'/RUB','Рубли за единицу валюты')}${panel('metalChart','Стоимость '+settings.metal,'Рубли за грамм')}${panel('fxNorm','Сравнение валют','Индекс: первое доступное значение = 100','wide')}${panel('rate','Ключевая ставка','% годовых','narrow')}</div><div class="note">Источник: Банк России. В нерабочие дни используется последнее действующее значение; дата исходной котировки хранится отдельно.</div>`;timeChart('fxChart',currency.map(r=>r.date),[{name:settings.finance,data:currency.map(r=>r.rate_rub),areaStyle:{opacity:.1}}],'₽');timeChart('metalChart',metal.map(r=>r.date),[{name:settings.metal,data:metal.map(r=>r.price_rub_per_gram)}],'₽/г');let [dates,s]=groupSeries(f.data,'currency','rate_rub');s=s.map(x=>{const first=x.data.find(v=>v!=null&&v!==0);return {...x,data:x.data.map(v=>v==null||!first?null:v/first*100)};});timeChart('fxNorm',dates,s);timeChart('rate',k.data.map(r=>r.date),[{name:'Ставка',data:k.data.map(r=>r.key_rate),step:'end'}],'%');$('fx').onchange=e=>{settings.finance=e.target.value;render();};$('metal').onchange=e=>{settings.metal=e.target.value;render();};}
async function news(t){const d=await api('api/series/news_daily',params());if(!valid(t))return;const rows=d.data,good=rows.filter(r=>r.data_available),dates=[...new Set(rows.map(r=>r.date))],covered=new Set(good.map(r=>r.date));const stats=[...new Set(rows.map(r=>r.topic_name))].map(name=>{const a=good.filter(r=>r.topic_name===name&&r.news_count!=null);return {name,count:a.length?a.reduce((s,r)=>s+r.news_count,0)/a.length:null};});view.innerHTML=kpis([['Покрытие',dates.length?num(covered.size/dates.length*100,2)+'%':'—','Дни с доступными данными','✓'],['Доступно дней',num(covered.size),`из ${dates.length}`,'▤'],['Тематики',num(stats.length),'Пересекающиеся категории','≋'],['Пропущено строк',num(rows.length-good.length),'Не заменяются нулями','!']])+`<div class="layout">${panel('newsVol','Новостная активность','Количество документов по тематикам','full','tall')}${panel('newsShare','Доля информационного потока','Процент документов по тематике')}${panel('newsTone','Тональность','Взвешенная оценка GKG')}${panel('newsRank','Средняя активность','Документов в доступный день','full')}</div><div class="note warn">GDELT GKG 1.0: категории могут пересекаться. Подсчёт относится к группам метаданных, а не к уникальным статьям. Отсутствующие архивы видны как разрывы графиков. Даты в UTC.</div>`;for(const [id,key,unit] of [['newsVol','news_count',''],['newsShare','coverage_percent','%'],['newsTone','average_tone','']]){const [dates,s]=groupSeries(rows,'topic',key,'date','topic_name');timeChart(id,dates,s,unit);}bar('newsRank',stats,'name','count');}
const reportLabels={date:'Дата',city_name:'Город',category_name:'Категория',quantity:'Количество',revenue:'Выручка, ₽',profit:'Прибыль, ₽',temperature_mean:'Температура, °C',european_aqi_mean:'AQI',usd_rub:'USD/RUB',economy_coverage:'Доля экономики, %',news_available:'Новости доступны'};
const reportCols=Object.keys(reportLabels);
async function reports(t){const d=await api('api/report',params({page,page_size:25}));if(!valid(t))return;const cols=allColumns?d.columns:reportCols.filter(c=>d.columns.includes(c));view.innerHTML=kpis([['Строки',num(d.total),'После применения фильтров','▤'],['Столбцы',num(d.columns.length),'Полная аналитическая витрина','≋'],['Страница',`${d.pages?page:0} / ${d.pages}`,'25 строк на страницу','▱'],['Форматы','3','CSV · Excel · Parquet','↓']])+`<div class="layout">${block('Обогащённый отчёт','Данные по дням, городам и категориям',`<div class="table-tools"><button class="secondary" id="cols">${allColumns?'Основные столбцы':'Все '+d.columns.length+' столбцов'}</button><span class="spacer"></span>${['csv','xlsx','parquet'].map(x=>`<a class="secondary" href="${esc(url('api/export',params({format:x})).href)}">↓ ${x.toUpperCase()}</a>`).join('')}</div>${table(d.data,cols,reportLabels)}<div class="pager"><button class="secondary" id="prev" ${page<=1?'disabled':''}>← Назад</button><span>${d.pages?page:0} из ${d.pages}</span><button class="secondary" id="next" ${page>=d.pages?'disabled':''}>Далее →</button></div>`,'full')}</div><div class="note">Внешние показатели повторяются в строках разных категорий. Не суммируйте валютные курсы, температуру или число новостей по строкам продаж. Экспорт учитывает текущие фильтры.</div>`;$('cols').onclick=()=>{allColumns=!allColumns;render();};$('prev').onclick=()=>{page--;render();};$('next').onclick=()=>{page++;render();};}
const features={temperature_mean:'Температура',precipitation_total:'Осадки',european_aqi_mean:'AQI',pm2_5_mean:'PM2.5',usd_rub:'USD/RUB',eur_rub:'EUR/RUB',gold_rub:'Золото',economy_coverage:'Доля экономики',logistics_tone:'Тональность логистики'};
const usable=x=>typeof x==='number'&&Number.isFinite(x);
function pearson(rows,x,y){const a=rows.filter(r=>usable(r[x])&&usable(r[y]));if(a.length<3)return {r:null,n:a.length};const mx=a.reduce((s,r)=>s+r[x],0)/a.length,my=a.reduce((s,r)=>s+r[y],0)/a.length;let xy=0,xx=0,yy=0;for(const z of a){const dx=z[x]-mx,dy=z[y]-my;xy+=dx*dy;xx+=dx*dx;yy+=dy*dy;}return {r:xx>0&&yy>0?Math.max(-1,Math.min(1,xy/Math.sqrt(xx*yy))):null,n:a.length};}
async function allReports(){const first=await api('api/report',params({page:1,page_size:100}));let rows=first.data;for(let start=2;start<=first.pages;start+=5){const batch=await Promise.all(Array.from({length:Math.min(5,first.pages-start+1)},(_,i)=>api('api/report',params({page:start+i,page_size:100}))));rows=rows.concat(batch.flatMap(r=>r.data));}return rows;}
let analyticsCache={key:null,rows:null};
async function analytics(t){const cacheKey=JSON.stringify(applied);let rows=analyticsCache.key===cacheKey?analyticsCache.rows:null;if(!rows){const raw=await allReports();const group=new Map();for(const r of raw){const key=r.date+'|'+r.city;let a=group.get(key);if(!a){a={...r,revenue:0,profit:0,quantity:0};group.set(key,a);}a.revenue+=r.revenue;a.profit+=r.profit;a.quantity+=r.quantity;}rows=[...group.values()];analyticsCache={key:cacheKey,rows};}if(!valid(t))return;const x=settings.x,result=pearson(rows,x,'revenue');const candidates=['revenue','profit','quantity',...Object.keys(features)];const labels={revenue:'Выручка',profit:'Прибыль',quantity:'Продажи',...features};const cells=[];candidates.forEach((a,i)=>candidates.forEach((b,j)=>{const r=pearson(rows,a,b);cells.push([j,i,r.r==null?'-':+r.r.toFixed(3),r.n]);}));const vals=Object.keys(features).map(key=>({label:features[key],...pearson(rows,key,'revenue')}));view.innerHTML=kpis([['Наблюдения',num(rows.length),'Одна строка на город и день','▤'],['Парных значений',num(result.n),'Без пропусков','≋'],['Корреляция r',num(result.r,3),features[x]+' / выручка','r'],['Метод','Pearson','Линейная связь','ƒ']])+`<div class="toolbar"><label for="feature">Фактор</label><select class="control" id="feature">${options(features,x)}</select></div><div class="layout">${panel('scatter','Фактор и выручка','Каждая точка — город и календарный день','wide','tall')}${block('Связь с выручкой','Коэффициент Пирсона и число пар',table(vals,['label','r','n'],{label:'Фактор',r:'r',n:'n'}),'narrow')}${panel('heat','Матрица корреляций','Пропуски исключаются отдельно для каждой пары','full','tall')}</div><div class="note warn">Продажи синтетические. Корреляция не доказывает причинность. При выборе всех городов различия их масштаба могут влиять на оценку; валютные и новостные показатели повторяются между городами. Постоянные признаки исключаются из расчёта r.</div>`;chart('scatter',{tooltip:{trigger:'item',confine:true,formatter:p=>`${esc(p.data[2])}<br>${esc(features[x])}: ${num(p.value[0],3)}<br>Выручка: ${cash(p.value[1])}`},grid:{left:15,right:22,top:15,bottom:40,containLabel:true},xAxis:{type:'value',name:features[x],nameLocation:'middle',nameGap:28,...axis,scale:true,splitLine:{lineStyle:{color:'#edf2ef'}}},yAxis:{type:'value',...axis,axisLabel:{formatter:v=>compact(v)},splitLine:{lineStyle:{color:'#edf2ef'}}},series:[{type:'scatter',symbolSize:8,itemStyle:{color:'#148b80',opacity:.65},data:rows.filter(r=>usable(r[x])).map(r=>[r[x],r.revenue,r.date+' · '+r.city_name])}]});chart('heat',{tooltip:{confine:true,formatter:p=>`${esc(labels[candidates[p.value[0]]])} / ${esc(labels[candidates[p.value[1]]])}<br>r = ${esc(p.value[2])} · n = ${p.value[3]}`},grid:{left:150,right:15,top:10,bottom:95},xAxis:{type:'category',data:candidates.map(k=>labels[k]),axisLabel:{rotate:35,fontSize:10,interval:0},splitArea:{show:true}},yAxis:{type:'category',data:candidates.map(k=>labels[k]),axisLabel:{fontSize:10},splitArea:{show:true}},visualMap:{dimension:2,min:-1,max:1,calculable:false,orient:'horizontal',left:'center',bottom:0,inRange:{color:['#bb6677','#faf9f4','#148b80']}},series:[{type:'heatmap',data:cells,label:{show:true,fontSize:9,formatter:p=>p.value[2]},itemStyle:{borderColor:'#fff',borderWidth:1},emphasis:{itemStyle:{shadowBlur:6}}}]});$('feature').onchange=e=>{settings.x=e.target.value;render();};}
async function monitor(t){const [h,d]=await Promise.all([api('health'),api('api/overview',params())]);if(!valid(t))return;const stamp=h.updated_at?new Date(h.updated_at).toLocaleString('ru-RU'):'—';const status=h.status==='ok';view.innerHTML=kpis([['Приложение',status?'Работает':'Кэш','Состояние /health','✓'],['Наборы в кэше',num(h.datasets),'Включая дневные представления','▤'],['Строк продаж',num(h.sales_records),'Полная витрина','≋'],['Обновление','120 сек','TTL кэша при запросах','↻']])+`<div class="layout">${block('Состояние компонентов','Проверка по действующему REST API',`<div class="status-list"><div class="status-row"><div><b>FastAPI</b><small>HTTP endpoint /health</small></div><span class="pill">Ответ получен</span></div><div class="status-row"><div><b>Object Storage</b><small>Последнее обновление: ${esc(stamp)}</small></div><span class="pill ${status?'':'warn'}">${status?'Доступен по данным кэша':'Резервный снимок'}</span></div><div class="status-row"><div><b>Аналитическая витрина</b><small>Parquet · предварительный SQL JOIN</small></div><span class="pill">${num(h.sales_records)} строк</span></div></div>`)}${block('Полнота источников','Для выбранного диапазона',qualityHTML(d.quality))}${block('Границы мониторинга','Фактические данные, без имитации метрик',`<div class="note">Этот экран показывает состояние Backend, последнее успешное чтение Object Storage и полноту витрины. Журналы ETL представлены ниже. Автоматическое расписание и Cloud.ru Monitoring ещё не подключены.</div>`,'full')}</div>`;}

const etlNames = {
    weather: 'Метеорология',
    air_quality: 'Экология',
    finance: 'Финансовые данные',
    news: 'Информационный фон',
    internal: 'Внутренние данные',
    enrichment: 'Аналитическое обогащение'
};

const etlStatuses = {
    success: 'Успешно',
    failed: 'Ошибка',
    running: 'Выполняется',
    interrupted: 'Прервано',
    skipped: 'Пропущено'
};

function etlTime(value) {
    if (!value) return '—';

    return new Date(value).toLocaleString('ru-RU', {
        timeZone: 'Europe/Moscow'
    });
}

async function monitorWithETL(t) {

    const [, data] = await Promise.all([
        monitor(t),
        api('api/etl/status').catch(() => null)
    ]);

    if (!valid(t)) return;

    const section = document.createElement('div');
    section.className = 'layout';

    if (!data || !data.available) {
        section.innerHTML = block(
            'ETL-конвейер',
            'Журнал выполнения',
            '<div class="note warn">Журнал ETL пока недоступен.</div>',
            'full'
        );

        view.append(section);
        return;
    }

    const latest = data.latest;

    const maxDuration = Math.max(
        1,
        ...latest.stages.map(
            s => s.duration_seconds || 0
        )
    );

    const stageHTML = latest.stages.map(s => {
        const duration = s.duration_seconds;
        const percent = (duration || 0) / maxDuration * 100;
        const ok = s.status === 'success';

        return `
            <div class="etl-stage">
                <div class="etl-stage-info">
                    <div>
                        <b>${esc(etlNames[s.code] || s.name)}</b>
                        <small>
                            ${esc(etlStatuses[s.status] || s.status)}
                        </small>
                    </div>
                    <strong>
                        ${num(duration, 3)} с
                    </strong>
                </div>
                <div class="etl-track">
                    <div class="etl-fill ${ok ? '' : 'failed'}"
                         style="width:${percent}%">
                    </div>
                </div>
            </div>
        `;
    }).join('');

    const history = data.history.map(r => ({
        started: etlTime(r.started_at),
        period: r.start_date + ' — ' + r.end_date,
        status: etlStatuses[r.status] || r.status,
        stages: r.successful_stages + ' / ' + r.total_stages,
        duration: r.duration_seconds
    }));

    section.innerHTML = block(
        'ETL-конвейер',
        'Фактические журналы из Cloud.ru Object Storage',
        kpis([
            [
                'Последний запуск',
                etlStatuses[latest.status] || latest.status,
                etlTime(latest.started_at) + ' МСК',
                '↻'
            ],
            [
                'Этапы',
                latest.successful_stages + ' / ' + latest.total_stages,
                'Успешно завершено',
                '✓'
            ],
            [
                'Продолжительность',
                num(latest.duration_seconds, 2) + ' с',
                'Полный цикл обработки',
                '◷'
            ],
            [
                'Запусков',
                num(data.total_runs),
                'Журналы в Object Storage',
                '▤'
            ]
        ]),
        'full'
    ) + block(
        'Этапы последнего запуска',
        latest.start_date + ' — ' + latest.end_date,
        stageHTML
    ) + panel(
        'etlDuration',
        'Производительность ETL',
        'Время выполнения каждого этапа, сек.'
    ) + block(
        'История запусков',
        'Последние 10 журналов · московское время',
        table(
            history,
            ['started', 'period', 'status', 'stages', 'duration'],
            {
                started: 'Дата запуска',
                period: 'Период данных',
                status: 'Статус',
                stages: 'Этапы',
                duration: 'Время, с'
            }
        ),
        'full'
    );

    view.append(section);

    chart('etlDuration', {
        tooltip: {
            trigger: 'axis',
            axisPointer: {type: 'shadow'}
        },
        grid: {
            left: 15,
            right: 35,
            top: 20,
            bottom: 20,
            containLabel: true
        },
        xAxis: {
            type: 'value',
            splitLine: {
                lineStyle: {color: '#edf2ef'}
            }
        },
        yAxis: {
            type: 'category',
            inverse: true,
            data: latest.stages.map(
                s => etlNames[s.code] || s.name
            ),
            axisLabel: {
                fontSize: 10
            }
        },
        series: [{
            type: 'bar',
            barMaxWidth: 24,
            data: latest.stages.map(s => ({
                value: s.duration_seconds,
                itemStyle: {
                    color: s.status === 'success'
                        ? '#148b80' : '#bb6677',
                    borderRadius: [0, 5, 5, 0]
                }
            })),
            label: {
                show: true,
                position: 'right'
            }
        }]
    });
}


const renderers={overview,weather:t=>environment(t,'weather'),air_quality:t=>environment(t,'air_quality'),finance,news,analytics,report:reports,monitor:monitorWithETL};
async function render(){if(!meta)return;
        $('period').textContent =
            (applied.start || meta.start_date)
                .split('-').reverse().join('.')
            + ' — ' +
            (applied.end || meta.end_date)
                .split('-').reverse().join('.');
        const t=++seq;dispose();showNotice('');view.innerHTML='<div class="loading"><div class="skeleton"></div><p style="margin-top:15px">Загружаем аналитическое представление…</p></div>';try{await renderers[current](t);}catch(e){if(valid(t))view.innerHTML=`<div class="error">Не удалось загрузить данные. ${esc(e.message)}<br><button class="secondary" id="retry" style="margin-top:12px">Повторить</button></div>`;if(valid(t)&&$('retry'))$('retry').onclick=render;}}
function readFilters(){return {start:$('start').value,end:$('end').value,city:$('cityWrap').hidden?'':$('city').value,category:$('categoryWrap').hidden?'':$('category').value};}
function changePage(){const selected=location.hash.slice(1);current=renderers[selected]?selected:'overview';const idx=pages.findIndex(p=>p[0]===current),p=pages[idx];$('title').textContent=p[1];$('crumb').textContent=p[1];$('subtitle').textContent=p[2];$('eyebrow').textContent='MARKET INTELLIGENCE / '+String(idx+1).padStart(2,'0');$('cityWrap').hidden=['finance','news','monitor'].includes(current);$('categoryWrap').hidden=!['overview','report','analytics'].includes(current);$('nav').querySelectorAll('a').forEach(a=>a.classList.toggle('active',a.hash==='#'+current));$('sidebar').classList.remove('open');page=1;applied=readFilters();render();}
async function healthBadge(){try{const h=await api('health');$('live').classList.toggle('warn',h.status!=='ok');$('live').innerHTML='<i></i> '+(h.status==='ok'?'Данные доступны':'Резервный кэш');}catch{$('live').classList.add('warn');$('live').innerHTML='<i></i> Нет связи';}}
async function init(){try{meta=await api('api/metadata');$('start').value=meta.start_date;$('end').value=meta.end_date;for(const id of ['start','end']){$(id).min=meta.start_date;$(id).max=meta.end_date;}$('period').textContent=meta.start_date.split('-').reverse().join('.')+' — '+meta.end_date.split('-').reverse().join('.');$('city').innerHTML='<option value="">Все города</option>'+options(Object.fromEntries(meta.cities.map(r=>[r.city,r.city_name])),'');$('category').innerHTML='<option value="">Все категории</option>'+options(Object.fromEntries(meta.categories.map(r=>[r.category,r.category_name])),'');changePage();healthBadge();}catch(e){view.innerHTML=`<div class="error">Не удалось загрузить исходные данные: ${esc(e.message)}<br><button class="secondary" id="retry">Повторить</button></div>`;$('retry').onclick=init;}}
$('nav').innerHTML=pages.map(([id,n,,path])=>`<a class="nav-item" href="#${id}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg>${esc(n)}</a>`).join('');
$('menu').onclick=()=>$('sidebar').classList.toggle('open');$('apply').onclick=()=>{if(!$('start').value||!$('end').value||$('start').value>$('end').value){showNotice('Укажите корректный диапазон дат.');return;}applied=readFilters();page=1;analyticsCache={key:null,rows:null};render();};$('reset').onclick=()=>{if(!meta)return;$('start').value=meta.start_date;$('end').value=meta.end_date;$('city').value='';$('category').value='';$('apply').click();};$('refresh').onclick=()=>{analyticsCache={key:null,rows:null};if(meta){render();healthBadge();}else init();};window.addEventListener('hashchange',changePage);init();
