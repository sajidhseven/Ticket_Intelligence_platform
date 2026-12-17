import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Activity, AlertTriangle, Brain, CheckCircle2, ClipboardCheck, ChevronRight, Plus, RefreshCw, Search } from "lucide-react";
import Sidebar from "../components/Sidebar";
import api from "../services/api";
import "./Incidents.css";

const blank = {title:"", service:"", severity:"high", symptoms:"", evidence:"", source:"manual", ticket_id:""};
const emptyPost = {root_cause:"", resolution_steps:"", runbook:"", runbook_outcome:"worked", failed_attempts:"", verification:"", lessons:"", verified:false};
const sample = {title:"Checkout API returns HTTP 500", service:"checkout-api", severity:"high", symptoms:"Checkout API HTTP 500 errors and database connection pool exhaustion", evidence:"Synthetic demo logs: connection pool exhausted; elevated HTTP 500 error rate after deployment.", source:"demo", ticket_id:""};
const samplePost = {root_cause:"Database connection pool exhausted after changed pool configuration.", resolution_steps:"Reviewed database pool metrics and deployment configuration.\nRestored the previously validated pool configuration in the demo environment.", runbook:"database.txt", runbook_outcome:"worked", failed_attempts:"Restarting the API alone did not resolve the exhaustion.", verification:"Synthetic test: database pool below configured capacity and checkout error rate returned to baseline.", lessons:"Validate pool configuration and watch error rates during releases.", verified:false};
const dateLabel = x => x ? new Date(x.endsWith("Z") || /[+-]\d\d:\d\d$/.test(x) ? x : x+"Z").toLocaleString() : "—";
const statusText = x => (x || "").replaceAll("_", " ");
function errorText(e) {
  const detail=e.response?.data?.detail;
  return typeof detail==="string"?detail:Array.isArray(detail)?detail.map(x=>x.msg).join("; "):"Request failed. Check the backend connection.";
}
function Field({label, children}) {return <label className="ir-field"><span>{label}</span>{children}</label>;}
function Steps({items}) {return <ol className="ir-steps">{items.map((x,i)=><li key={i}>{x}</li>)}</ol>;}

export default function Incidents() {
  const [params]=useSearchParams();
  const linkedTicket=params.get("ticket");
  const linkedIncident=params.get("incident");
  const [data,setData]=useState(null), [selected,setSelected]=useState(null);
  const [form,setForm]=useState(()=>linkedTicket?{...blank,title:`Incident from ticket #${linkedTicket}`,source:"ticket",ticket_id:linkedTicket}:blank), [post,setPost]=useState(emptyPost);
  const [creating,setCreating]=useState(Boolean(linkedTicket)), [busy,setBusy]=useState(false);
  const [error,setError]=useState(""), [search,setSearch]=useState(""), [filter,setFilter]=useState("all");
  const [compare,setCompare]=useState(null);
  const [alertMetrics,setAlertMetrics]=useState(null), [lastAlert,setLastAlert]=useState(null), [notice,setNotice]=useState("");
  const load=async()=>{const r=(await api.get("/incidents")).data;setData(r);return r;};
  const loadAlerts=async()=>{setAlertMetrics((await api.get("/alerts/metrics")).data);};
  useEffect(()=>{
    let active=true;
    api.get("/incidents").then(r=>{
      if(!active)return;
      setData(r.data);
      if(linkedIncident){const record=r.data.incidents.find(i=>i.id===linkedIncident);if(record){setSelected(record);setCreating(false);}else setError("Linked incident not found.");}
    }).catch(e=>{if(active)setError(errorText(e));});
    api.get("/alerts/metrics").then(r=>{if(active)setAlertMetrics(r.data);}).catch(()=>{});
    return ()=>{active=false;};
  },[linkedIncident]);
  const select = row => { setSelected(row); setPost(emptyPost); setCompare(null); setCreating(false); setError(""); };
  const action = async fn => {setBusy(true);setError("");setNotice("");try{await fn();}catch(e){setError(errorText(e));}finally{setBusy(false);}};
  const change=(key,val)=>setForm(f=>({...f,[key]:val}));
  const changePost=(key,val)=>setPost(f=>({...f,[key]:val}));
  const submit=e=>{e.preventDefault();action(async()=>{const payload={...form,ticket_id:form.ticket_id?Number(form.ticket_id):null};const row=(await api.post("/incidents",payload)).data;select(row);setForm(blank);await load();});};
  const investigation=enabled=>action(async()=>{
    const old=selected.investigation;
    const row=(await api.post(`/incidents/${selected.id}/investigate`,{use_memory:enabled})).data;
    if(old && old.memory.provider!==row.investigation.memory.provider) setCompare(old);
    setSelected(row);await load();
  });
  const close=e=>{e.preventDefault();action(async()=>{const row=(await api.post(`/incidents/${selected.id}/postmortem`,{...post,resolution_steps:post.resolution_steps.split("\n").map(s=>s.trim()).filter(Boolean)})).data;setSelected(row);await load();});};
  const retry=()=>action(async()=>{const row=(await api.post(`/incidents/${selected.id}/sync-memory`)).data;setSelected(row);await load();});
  const sendAlert=(replay=false)=>action(async()=>{
    const result=(await api.post("/alerts/demo",replay?{event_id:lastAlert}:{})).data;
    setLastAlert(result.event_id);select(result.incident);setNotice(result.warning || (result.duplicate? "Duplicate alert received: existing incident reused (no new incident).":"Synthetic monitoring alert received. Incident created and automatically investigated."));
    await Promise.all([load(),loadAlerts()]);
  });
  const rows=(data?.incidents||[]).filter(r=>(filter==="all"||r.status===filter)&&[r.title,r.service,r.symptoms].join(" ").toLowerCase().includes(search.toLowerCase()));
  const inv=selected?.investigation;
  return <div className="app-layout"><Sidebar/><main className="main-content ir">
    <header className="ir-header"><div><div className="ir-kicker"><Activity size={18}/> Incident response</div><h1>Incident intelligence</h1><p>Investigate issues, verify fixes, and reuse proven post-mortems.</p></div>
      <button className="ir-primary" disabled={busy} onClick={()=>{setCreating(true);setSelected(null);setForm(blank);setError("");}}><Plus size={18}/> New incident</button>
    </header>
    {error&&<div role="alert" className="ir-error">{error}</div>}
    {notice&&<div role="status" className="ir-notice">{notice}</div>}
    <div className="ir-stats">
      {[["Active incidents",data?.metrics.open,AlertTriangle],["Resolved",data?.metrics.resolved,CheckCircle2],["Verified memories",data?.metrics.retained,Brain],["Hindsight synced",data?.metrics.hindsight_synced,ClipboardCheck]].map(([label,val,Icon])=><div key={label} className="ir-stat"><Icon size={20}/><span>{label}</span><strong>{val??"—"}</strong></div>)}
    </div>
    <section className="ir-panel ir-monitor"><div className="ir-monitor-main"><div><div className="ir-kicker"><Activity size={16}/> Monitoring alerts</div><h2>Automated incident intake</h2><p>Send a synthetic monitoring alert to create and investigate an incident using memory. Replay checks duplicate suppression.</p></div><div className="ir-monitor-actions"><button className="ir-primary" disabled={busy} onClick={()=>sendAlert(false)}><Activity size={17}/>{busy?"Working…":"Send demo alert"}</button><button className="ir-secondary" disabled={busy||!lastAlert} onClick={()=>sendAlert(true)}><RefreshCw size={16}/> Replay last alert</button></div></div><div className="ir-monitor-metrics"><div><strong>{alertMetrics?.unique_alerts??"—"}</strong><span>Unique alerts</span></div><div><strong>{alertMetrics?.duplicate_deliveries??"—"}</strong><span>Duplicate deliveries suppressed</span></div><div><strong>{data?.metrics.mttr_minutes==null?"—":data.metrics.mttr_minutes+" min"}</strong><span>Mean time to close · {data?.metrics.mttr_sample_size??0} non-demo records</span></div><div><strong>{alertMetrics?alertMetrics.webhook_configured?"Ready":"Disabled":"—"}</strong><span>External webhook</span></div></div></section>
    <div className="ir-provider"><Brain size={16}/><strong>Memory:</strong> {data?.memory_provider==="hindsight"?"Hindsight configured (sync status shown per incident)":data?"Local persistent history · Hindsight not configured":"Checking configuration"}</div>
    <div className="ir-layout">
      <section className="ir-panel ir-list"><div className="ir-panel-head"><h2>Incidents</h2><button className="ir-icon" title="Refresh" disabled={busy} onClick={()=>action(()=>Promise.all([load(),loadAlerts()]))}><RefreshCw size={17}/></button></div>
        <div className="ir-search"><Search size={16}/><input placeholder="Search incidents" value={search} onChange={e=>setSearch(e.target.value)}/></div>
        <select aria-label="Filter status" value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All statuses</option><option value="open">Open</option><option value="investigating">Investigating</option><option value="resolved">Resolved</option></select>
        {rows.length===0&&<p className="ir-muted">{data?"No matching incidents.":"Loading incidents…"}</p>}
        {rows.map(row=><button key={row.id} disabled={busy} className={`ir-list-item ${selected?.id===row.id?"selected":""}`} onClick={()=>select(row)}><div><span className={`ir-severity ${row.severity}`}>{row.severity}</span><strong>{row.title}</strong><small>{row.service} · {statusText(row.status)}{row.source==="demo"?" · demo":""}</small></div><ChevronRight size={16}/></button>)}
      </section>
      <section className="ir-panel ir-detail">
        {creating?<><div className="ir-panel-head"><h2>Report an incident</h2><button className="ir-secondary" onClick={()=>setForm(sample)}>Fill demo example</button></div>
          <form onSubmit={submit} className="ir-form">
            <Field label="Incident title"><input required maxLength={200} value={form.title} onChange={e=>change("title",e.target.value)}/></Field>
            <div className="ir-form-grid"><Field label="Affected service"><input required maxLength={100} value={form.service} onChange={e=>change("service",e.target.value)}/></Field><Field label="Severity"><select value={form.severity} onChange={e=>change("severity",e.target.value)}>{["low","medium","high","critical"].map(s=><option key={s}>{s}</option>)}</select></Field></div>
            <div className="ir-form-grid"><Field label="Source"><select value={form.source} onChange={e=>change("source",e.target.value)}>{["manual","monitoring","ticket","demo"].map(s=><option key={s}>{s}</option>)}</select></Field><Field label="Related support ticket ID (optional)"><input type="number" min={1} required={form.source==="ticket"} value={form.ticket_id} onChange={e=>change("ticket_id",e.target.value)}/></Field></div>
            <Field label="Reported symptoms"><textarea required maxLength={4000} rows={3} value={form.symptoms} onChange={e=>change("symptoms",e.target.value)}/></Field>
            <Field label="Operational evidence (sanitized logs, metrics, deployments)"><textarea maxLength={12000} rows={5} value={form.evidence} onChange={e=>change("evidence",e.target.value)}/></Field>
            <p className="ir-muted">Do not include secrets, customer data or sensitive production details, especially with cloud memory/AI enabled.</p>
            <button className="ir-primary" disabled={busy}>{busy?"Saving…":"Create incident"}</button>
          </form></>:selected?<><div className="ir-panel-head"><div><div className="ir-kicker">{statusText(selected.status)} · {selected.source}{selected.ticket_id?` · Ticket #${selected.ticket_id}`:""}</div><h2>{selected.title}</h2><p>{selected.service} · {dateLabel(selected.created_at)}</p></div><span className={`ir-severity ${selected.severity}`}>{selected.severity}</span></div>
            <div className="ir-section"><h3>Reported symptoms</h3><p>{selected.symptoms}</p><h3>Operational evidence</h3><pre>{selected.evidence||"No evidence supplied."}</pre></div>
            {selected.status!=="resolved"&&<div className="ir-actions"><button className="ir-primary" disabled={busy} onClick={()=>investigation(true)}><Brain size={17}/>{busy?"Working…":"Investigate with memory"}</button><button className="ir-secondary" disabled={busy} onClick={()=>investigation(false)}>Investigate without memory</button></div>}
            {inv&&<div className="ir-section">
              <div className="ir-panel-head"><h3>Investigation</h3><span className="ir-tag">{statusText(inv.reasoning_mode)}</span></div>
              {inv.warning&&<p className="ir-warning">{inv.warning}</p>}
              <h4>Root cause hypothesis — unconfirmed</h4><p>{inv.hypothesis}</p>
              <h4>Suggested steps</h4><Steps items={inv.steps}/>
              <h4>Validation checks</h4><Steps items={inv.verification}/>
              <h4>Evidence sources</h4><div className="ir-tags">{inv.evidence.map((x,i)=><span className="ir-tag" key={i}>{x.source}</span>)}</div>
              <div className="ir-memory"><div className="ir-panel-head"><h3><Brain size={18}/> Memory recall</h3><span className="ir-tag">{inv.memory.provider}</span></div>
                {inv.memory.warning&&<p className="ir-warning">{inv.memory.warning}</p>}
                <p>{inv.memory.matches.length} matching verified local post-mortem(s) · {inv.memory.hindsight_facts.length} Hindsight facts</p>
                {inv.memory.matches.map(m=><details key={m.id}><summary>{m.title} · {m.service}</summary><p>Confirmed cause: {m.postmortem.root_cause}</p><Steps items={m.postmortem.resolution_steps}/><p>Runbook: {m.postmortem.runbook} ({statusText(m.postmortem.runbook_outcome)})</p><p>Failed attempts: {m.postmortem.failed_attempts||"None reported"}</p><p>Verification: {m.postmortem.verification}</p><small>Source: {m.id} · Verified by {m.verified_by}</small></details>)}
                {inv.memory.hindsight_facts.length>0&&<details open><summary>Hindsight recall</summary><ul>{inv.memory.hindsight_facts.map((f,i)=><li key={i}>{f}</li>)}</ul></details>}
                {inv.memory.reflection&&<><h4>Hindsight reflection (historical lessons)</h4><p>{inv.memory.reflection}</p></>}
              </div>
              {compare&&<details className="ir-compare" open><summary>Previous investigation: {compare.memory.provider}</summary><p>{compare.hypothesis}</p><Steps items={compare.steps}/><p>{compare.memory.matches.length} local matches; {compare.memory.hindsight_facts.length} Hindsight facts</p></details>}
            </div>}
            {selected.status==="investigating"&&<div className="ir-section"><div className="ir-panel-head"><h3>Verify & close incident</h3>{selected.source==="demo"&&<button className="ir-secondary" onClick={()=>setPost({...samplePost,root_cause:"SIMULATED: "+samplePost.root_cause})}>Fill demo post-mortem</button>}</div>
              <p className="ir-muted">A human must validate the repair and record the actual results. This agent does not execute infrastructure changes.</p>
              <form className="ir-form" onSubmit={close}>
                <Field label="Confirmed root cause"><textarea required value={post.root_cause} onChange={e=>changePost("root_cause",e.target.value)}/></Field>
                <Field label="Actual successful resolution steps (one per line)"><textarea required rows={4} value={post.resolution_steps} onChange={e=>changePost("resolution_steps",e.target.value)}/></Field>
                <div className="ir-form-grid"><Field label="Runbook used (or None)"><input required value={post.runbook} onChange={e=>changePost("runbook",e.target.value)}/></Field><Field label="Runbook outcome"><select value={post.runbook_outcome} onChange={e=>changePost("runbook_outcome",e.target.value)}>{["worked","partially_worked","did_not_work","not_used"].map(x=><option key={x} value={x}>{statusText(x)}</option>)}</select></Field></div>
                <Field label="Failed attempts"><textarea value={post.failed_attempts} onChange={e=>changePost("failed_attempts",e.target.value)}/></Field>
                <Field label="Recovery evidence"><textarea required value={post.verification} onChange={e=>changePost("verification",e.target.value)}/></Field>
                <Field label="Lessons / prevention"><textarea value={post.lessons} onChange={e=>changePost("lessons",e.target.value)}/></Field>
                <label className="ir-check"><input type="checkbox" checked={post.verified} onChange={e=>changePost("verified",e.target.checked)}/> I verified the outcome and confirm that this sanitized record may be retained.</label>
                <button className="ir-primary" disabled={busy||!post.verified}><ClipboardCheck size={17}/> Close & retain post-mortem</button>
              </form></div>}
            {selected.postmortem&&<div className="ir-section ir-closed"><h3>Verified post-mortem</h3><p>Verified by {selected.verified_by} · {dateLabel(selected.resolved_at)}</p><h4>Confirmed root cause</h4><p>{selected.postmortem.root_cause}</p><h4>Resolution steps</h4><Steps items={selected.postmortem.resolution_steps}/><p>Runbook: {selected.postmortem.runbook} ({statusText(selected.postmortem.runbook_outcome)})</p><p>Failed attempts: {selected.postmortem.failed_attempts||"None reported"}</p><p>Verification: {selected.postmortem.verification}</p><p>Lessons: {selected.postmortem.lessons||"None reported"}</p><span className="ir-tag">Memory: {statusText(selected.memory_status)}</span>{selected.memory_status==="sync_failed"&&<p className="ir-warning">Cloud sync failed; the verified record is still saved locally. Check the Cloud API key, endpoint and backend terminal, then retry.</p>}{selected.memory_status!=="hindsight_retained"&&data?.memory_provider==="hindsight"&&<button className="ir-secondary" disabled={busy} onClick={retry}>Sync to Hindsight</button>}</div>}
          </>:<div className="ir-empty"><Activity size={38}/><h2>Select an incident</h2><p>Create a new incident or select one from the list to investigate.</p><button className="ir-primary" onClick={()=>{setCreating(true);setForm(sample);}}>Try demo incident</button></div>}
      </section>
    </div>
  </main></div>;
}
