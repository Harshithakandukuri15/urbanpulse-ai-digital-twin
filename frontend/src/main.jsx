import React,{useEffect,useState} from "react";
import {createRoot} from "react-dom/client";
import {
  Activity,Map,Network,TrendingUp,ShieldAlert,
  Gauge,LayoutDashboard,Download
} from "lucide-react";
import {
  ResponsiveContainer,BarChart,Bar,LineChart,Line,
  ScatterChart,Scatter,XAxis,YAxis,Tooltip,CartesianGrid,Legend
} from "recharts";
import "./style.css";

const modules=[
  ["overview","Overview",LayoutDashboard],
  ["geospatial","Geospatial Intelligence",Map],
  ["network","Transport Network",Network],
  ["forecasting","AI Forecasting",TrendingUp],
  ["simulation","Disruption Simulator",ShieldAlert],
  ["evaluation","Model Evaluation",Gauge],
  ["monitoring","System Monitoring",Activity]
];

const recorded=import.meta.env.VITE_PUBLIC_DEMO==="true";
const number=v=>typeof v==="number"
  ?v.toLocaleString(undefined,{maximumFractionDigits:2})
  :String(v??"Unavailable");

function Metric({label,value}){
  return <article className="metric">
    <small>{label}</small>
    <strong>{number(value)}</strong>
  </article>
}

function Panel({title,children}){
  return <section className="panel">
    <h2>{title}</h2>{children}
  </section>
}

function App(){
  const [page,setPage]=useState("overview");
  const [data,setData]=useState({});
  const [error,setError]=useState("");
  const [scenario,setScenario]=useState(1);

  useEffect(()=>{
    Promise.all(modules.slice(1).map(async ([key])=>{
      const url=recorded
        ?`/demo/${key}.json`
        :`/api/v1/reports/${key}`;
      const response=await fetch(url);
      if(!response.ok)throw Error(`Unavailable: ${key}`);
      return [key,await response.json()];
    })).then(rows=>setData(Object.fromEntries(rows)))
       .catch(e=>setError(e.message));
  },[]);

  const g=data.geospatial;
  const n=data.network;
  const f=data.forecasting;
  const s=data.simulation;
  const e=data.evaluation;
  const m=data.monitoring;

  function exportReport(){
    const report=page==="overview"?data:data[page];
    const url=URL.createObjectURL(new Blob(
      [JSON.stringify(report,null,2)],
      {type:"application/json"}
    ));
    const link=document.createElement("a");
    link.href=url;
    link.download=`urbanpulse-${page}.json`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return <div className="layout">
    <aside>
      <div className="brand"><Activity/> UrbanPulse</div>
      <p className="sub">MOBILITY INTELLIGENCE</p>
      <nav>{modules.map(([key,label,Icon])=>
        <button key={key}
          className={page===key?"active":""}
          onClick={()=>setPage(key)}>
          <Icon size={18}/>{label}
        </button>
      )}</nav>
      <footer>Paris / Ile-de-France<br/>Engineering prototype</footer>
    </aside>
    <main>
      <header>
        <div>
          <div className="eyebrow">TRANSPORT DIGITAL TWIN</div>
          <h1>{modules.find(x=>x[0]===page)[1]}</h1>
        </div>
        <button className="export" onClick={exportReport}
          disabled={!g}><Download size={16}/> Export report</button>
      </header>
      <div className="notice">
        {recorded?"Recorded demonstration":"Local analytics"}
        {" | Scheduled transport data | No live passenger tracking"}
      </div>
      {error&&<p role="alert">{error}</p>}
      {!g&&!error&&<p>Loading analytics...</p>}
      {g&&<>
        {page==="overview"&&<>
          <div className="hero">
            <h2>Understand the transport network.</h2>
            <p>Geospatial analytics, network science,
            machine learning and controlled disruption scenarios.</p>
          </div>
          <div className="metrics">
            <Metric label="Valid stop locations" value={g.valid_coordinates}/>
            <Metric label="Network nodes" value={n.nodes}/>
            <Metric label="Directed edges" value={n.edges}/>
            <Metric label="Quality checks passed" value={e.checks_passed}/>
          </div>
          <Panel title="Scheduled activity evaluation">
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={f.hourly}>
                <CartesianGrid stroke="#26354a"/>
                <XAxis dataKey="hour"/><YAxis/><Tooltip/><Legend/>
                <Line dataKey="activity" stroke="#22d3ee"/>
                <Line dataKey="prediction" stroke="#a78bfa"/>
              </LineChart>
            </ResponsiveContainer>
          </Panel>
        </>}
        {page==="geospatial"&&<>
          <div className="metrics">
            <Metric label="Valid coordinates" value={g.valid_coordinates}/>
            <Metric label="Occupied 1 km cells" value={g.occupied_cells}/>
            <Metric label="Excluded coordinates" value={g.excluded_coordinates}/>
          </div>
          <Panel title="Transport stop coordinate distribution">
            {g.points?.length?
            <ResponsiveContainer width="100%" height={420}>
              <ScatterChart>
                <CartesianGrid stroke="#26354a"/>
                <XAxis type="number" dataKey="longitude"
                  domain={["dataMin","dataMax"]} name="Longitude"/>
                <YAxis type="number" dataKey="latitude"
                  domain={["dataMin","dataMax"]} name="Latitude"/>
                <Tooltip/><Scatter data={g.points} fill="#22d3ee"/>
              </ScatterChart>
            </ResponsiveContainer>:
            <p>Individual coordinates omitted from public demo.</p>}
            <small>Coordinate plot, not a street map.</small>
          </Panel>
        </>}
        {page==="network"&&<>
          <div className="metrics">
            <Metric label="Nodes" value={n.nodes}/>
            <Metric label="Edges" value={n.edges}/>
            <Metric label="Connected components" value={n.weak_components}/>
            <Metric label="Largest component" value={n.largest_component}/>
          </div>
          <Panel title="Top network hubs by PageRank">
            <ResponsiveContainer width="100%" height={350}>
              <BarChart data={n.top_hubs.map((x,i)=>({...x,rank:i+1}))}>
                <XAxis dataKey="rank"/><YAxis/><Tooltip/>
                <Bar dataKey="pagerank" fill="#a78bfa"/>
              </BarChart>
            </ResponsiveContainer>
          </Panel>
        </>}
        {page==="forecasting"&&<>
          <div className="metrics">
            <Metric label="Model MAE" value={f.mae}/>
            <Metric label="Model RMSE" value={f.rmse}/>
            <Metric label="Baseline MAE" value={f.baseline_mae}/>
            <Metric label="Baseline RMSE" value={f.baseline_rmse}/>
            <Metric label="RMSE improvement (%)"
              value={100*(f.baseline_rmse-f.rmse)/f.baseline_rmse}/>
            <Metric label="Test observations" value={f.test_observations}/>
          </div>
          <Panel title="Held-out schedule activity">
            <ResponsiveContainer width="100%" height={360}>
              <LineChart data={f.hourly}>
                <CartesianGrid stroke="#26354a"/>
                <XAxis dataKey="hour"/><YAxis/><Tooltip/><Legend/>
                <Line dataKey="activity" stroke="#22d3ee"/>
                <Line dataKey="prediction" stroke="#a78bfa"/>
                <Line dataKey="baseline" stroke="#f59e0b"/>
              </LineChart>
            </ResponsiveContainer>
            <p>{f.evaluation_scope}</p>
          </Panel>
        </>}
        {page==="simulation"&&<>
          <Panel title="Hypothetical transport hub closures">
            <label>Number of closed hubs: </label>
            <select value={scenario}
              onChange={x=>setScenario(Number(x.target.value))}>
              {[1,3,5,10].map(v=><option key={v}>{v}</option>)}
            </select>
            {s.scenarios.filter(x=>x.closed_hubs===scenario).map(x=>
              <div className="metrics" key={x.closed_hubs}>
                <Metric label="Connection loss (%)"
                  value={x.scheduled_connection_loss_pct}/>
                <Metric label="Removed edges" value={x.removed_edges}/>
                <Metric label="Remaining nodes" value={x.remaining_nodes}/>
              </div>
            )}
            <p>Precomputed scenarios. Not observed passenger impacts.</p>
          </Panel>
          <Panel title="Scenario comparison">
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={s.scenarios}>
                <XAxis dataKey="closed_hubs"/><YAxis/><Tooltip/>
                <Bar dataKey="scheduled_connection_loss_pct" fill="#fb7185"/>
              </BarChart>
            </ResponsiveContainer>
          </Panel>
        </>}
        {page==="evaluation"&&<>
          <div className="metrics">
            <Metric label="Checks passed" value={e.checks_passed}/>
            <Metric label="Total checks" value={e.checks_total}/>
            <Metric label="MAE beats baseline"
              value={e.model_beats_baseline?"Yes":"No"}/>
            <Metric label="RMSE improvement (%)"
              value={100*(f.baseline_rmse-f.rmse)/f.baseline_rmse}/>
          </div>
          <Panel title="Validation results">
            {Object.entries(e.checks).map(([key,value])=>
              <div className="check" key={key}>
                {key.replaceAll("_"," ")}
                <strong>{value?"PASS":"FAIL"}</strong>
              </div>
            )}
          </Panel>
        </>}
        {page==="monitoring"&&<>
          <div className="metrics">
            <Metric label="Compute seconds" value={m.total_compute_seconds}/>
            <Metric label="Paid API calls" value={0}/>
          </div>
          <Panel title="Pipeline execution checkpoints">
            {Object.entries(m.phases).map(([key,value])=>
              <div className="check" key={key}>
                {key}<strong>{value.status} / {value.elapsed_seconds}s</strong>
              </div>
            )}
          </Panel>
        </>}
      </>}

      <div className="source-attribution"
           id="urbanpulse-source-attribution">
        Data source: Ile-de-France Mobilites |
        GTFS snapshot acquired 25 December 2026 |
        <a href="https://prim.iledefrance-mobilites.fr/en/licences"
           target="_blank" rel="noreferrer">
          Licence Mobilites
        </a>
        <p>Independent educational project.
        Not an official IDFM transport service.</p>
      </div>
    </main>
  </div>
}

createRoot(document.getElementById("root")).render(<App/>);
