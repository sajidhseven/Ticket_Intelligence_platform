import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, ArrowUpRight, Brain, ChevronLeft, ChevronRight, ClipboardList, Plus, RefreshCw, ShieldCheck, Ticket, UsersRound } from "lucide-react";
import Sidebar from "../components/Sidebar";
import api, { authErrorMessage } from "../services/api";
import "./AdminDashboard.css";

const roles = ["viewer", "support_agent", "admin"];
const blank = { username: "", email: "", password: "", role: "viewer" };
const readable = v => String(v ?? "unknown").replaceAll("_"," ");
const dateLabel = value => value ? new Date(value.endsWith("Z") || /[+-]\d\d:\d\d$/.test(value) ? value : value+"Z").toLocaleString() : "—";
function Pill({value}) { return <span className={"ad-pill ad-"+String(value).replaceAll("_","-")}>{readable(value)}</span>; }
function Stat({icon: Icon, label, value, sub}) { return <div className="ad-stat"><div className="ad-stat-icon"><Icon size={20}/></div><span>{label}</span><strong>{value ?? "—"}</strong><small>{sub}</small></div>; }
function Empty({text}){return <div className="ad-empty">{text}</div>;}

export default function AdminDashboard(){
    const [overview,setOverview]=useState(null), [users,setUsers]=useState([]), [total,setTotal]=useState(0);
    const [audit,setAudit]=useState([]), [page,setPage]=useState(0), [q,setQ]=useState(""), [search,setSearch]=useState("");
    const [tab,setTab]=useState("users"), [creating,setCreating]=useState(false), [form,setForm]=useState(blank);
    const [edit,setEdit]=useState(null), [busy,setBusy]=useState(false), [loading,setLoading]=useState(true);
    const [error,setError]=useState(""), [notice,setNotice]=useState("");
    const [refresh,setRefresh]=useState(0);
    useEffect(()=>{
        let active=true;
        Promise.all([api.get("/admin/overview"),api.get("/admin/users",{params:{q:search,offset:page*25,limit:25}}),api.get("/admin/audit")])
            .then(([o,u,a])=>{if(active){setOverview(o.data);setUsers(u.data.users);setTotal(u.data.total);setAudit(a.data);setLoading(false);}})
            .catch(e=>{if(active){setError(authErrorMessage(e));setLoading(false);}});
        return ()=>{active=false;};
    },[page,search,refresh]);
    const run=async fn=>{setBusy(true);setError("");setNotice("");try{await fn();setRefresh(x=>x+1);}catch(e){setError(authErrorMessage(e));}finally{setBusy(false);}};
    const create=e=>{e.preventDefault();run(async()=>{await api.post("/admin/users",form);setForm(blank);setCreating(false);setNotice("User created. They can now sign in.");});};
    const save=e=>{e.preventDefault();if(!edit)return;run(async()=>{await api.patch(`/admin/users/${edit.id}`,{role:edit.role,is_active:edit.is_active});setNotice("User permissions updated.");setEdit(null);});};
    const me=overview?.current_user;
    const incidents=overview?.recent_incidents||[], tickets=overview?.recent_tickets||[];
    const userCount=overview?.users.total, active=overview?.users.active;
    const open=(overview?.incidents.total??0)-(overview?.incidents.by_status.resolved??0);
    const synced=overview?.memory.by_status.hindsight_retained??0;
    return <div className="app-layout"><Sidebar/><main className="main-content ad">
        <header className="ad-header"><div><div className="ad-kicker"><ShieldCheck size={17}/> Administration</div><h1>Admin dashboard</h1><p>Manage access, monitor support activity and review incident memory.</p></div><button className="ad-secondary" onClick={()=>{setError("");setRefresh(x=>x+1);}} disabled={busy}><RefreshCw size={17}/> Refresh</button></header>
        {error&&<div role="alert" className="ad-error">{error}</div>}{notice&&<div role="status" className="ad-success">{notice}</div>}
        <div className="ad-stats">
            <Stat icon={UsersRound} label="Users" value={userCount} sub={overview?`${active} active accounts`:"Loading…"}/>
            <Stat icon={Ticket} label="Support tickets" value={overview?.tickets.total} sub={overview?`${overview.tickets.by_status.resolved??0} resolved`:"Loading…"} />
            <Stat icon={Activity} label="Active incidents" value={overview?open:null} sub={overview?`${overview.incidents.by_status.resolved??0} resolved`:"Loading…"} />
            <Stat icon={Brain} label="Hindsight synced" value={overview?synced:null} sub={overview?overview.memory.provider==="hindsight"?"Cloud memory configured":"Local memory mode":"Loading…"} />
        </div>
        <section className="ad-panel">
            <nav className="ad-tabs" aria-label="Administration sections">
                {[["users","Users",UsersRound],["tickets","Tickets",Ticket],["incidents","Incidents",Activity],["memory","Memory",Brain],["audit","Audit log",ClipboardList]].map(([key,label,Icon])=><button key={key} className={tab===key?"active":""} onClick={()=>{setTab(key);setEdit(null);setCreating(false);}}><Icon size={17}/>{label}</button>)}
            </nav>
            {loading?<Empty text="Loading administration data…"/>:!overview?<Empty text="Unable to load administration data. Check your connection and permissions."/>:
            tab==="users"?<div className="ad-content">
                <div className="ad-section-head"><div><h2>User management</h2><p>Assign roles and control who can access the workspace.</p></div><button className="ad-primary" disabled={busy} onClick={()=>{setCreating(v=>!v);setEdit(null);}}><Plus size={17}/> Create user</button></div>
                {creating&&<form className="ad-form" onSubmit={create}><h3>Create an account</h3><div className="ad-form-grid">
                    <label>Username<input required maxLength={100} value={form.username} onChange={e=>setForm(f=>({...f,username:e.target.value}))}/></label>
                    <label>Email<input required type="email" value={form.email} onChange={e=>setForm(f=>({...f,email:e.target.value}))}/></label>
                    <label>Initial password<input required minLength={8} type="password" autoComplete="new-password" value={form.password} onChange={e=>setForm(f=>({...f,password:e.target.value}))}/></label>
                    <label>Role<select value={form.role} onChange={e=>setForm(f=>({...f,role:e.target.value}))}>{roles.map(r=><option key={r} value={r}>{readable(r)}</option>)}</select></label>
                </div><div className="ad-actions"><button className="ad-primary" disabled={busy}>Create account</button><button type="button" className="ad-secondary" onClick={()=>{setCreating(false);setForm(blank);}}>Cancel</button></div></form>}
                {edit&&<form className="ad-form" onSubmit={save}><h3>Edit {edit.username}</h3><div className="ad-form-grid">
                    <label>Role<select value={edit.role} onChange={e=>setEdit(v=>({...v,role:e.target.value}))}>{roles.map(r=><option key={r} value={r}>{readable(r)}</option>)}</select></label>
                    <label>Account access<select value={String(edit.is_active)} onChange={e=>setEdit(v=>({...v,is_active:e.target.value==="true"}))}><option value="true">Active</option><option value="false">Inactive</option></select></label>
                </div><p className="ad-muted">Changes apply to backend authorization immediately. Deactivating an account blocks API access.</p><div className="ad-actions"><button className="ad-primary" disabled={busy}>Save changes</button><button type="button" className="ad-secondary" onClick={()=>setEdit(null)}>Cancel</button></div></form>}
                <form className="ad-search" onSubmit={e=>{e.preventDefault();setPage(0);setSearch(q);}}><input aria-label="Search users" placeholder="Search by username or email" value={q} onChange={e=>setQ(e.target.value)}/><button className="ad-secondary">Search</button></form>
                <div className="ad-table-wrap"><table><thead><tr><th>Username</th><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr></thead><tbody>{users.map(u=><tr key={u.id}><td><strong>{u.username}</strong>{u.id===me?.id&&<small>Current account</small>}</td><td>{u.email}</td><td><Pill value={u.role}/></td><td><Pill value={u.is_active?"active":"inactive"}/></td><td>{u.id===me?.id?<span className="ad-muted">Protected</span>:<button className="ad-secondary" disabled={busy} onClick={()=>{setEdit({...u});setCreating(false);}}>Edit</button>}</td></tr>)}</tbody></table>{users.length===0&&<Empty text="No users match the search."/>}</div>
                <div className="ad-pagination"><span>{total? page*25+1:0}–{Math.min((page+1)*25,total)} of {total} users</span><div><button className="ad-icon" aria-label="Previous page" disabled={page===0} onClick={()=>setPage(p=>p-1)}><ChevronLeft size={18}/></button><button className="ad-icon" aria-label="Next page" disabled={(page+1)*25>=total} onClick={()=>setPage(p=>p+1)}><ChevronRight size={18}/></button></div></div>
            </div>:tab==="tickets"?<div className="ad-content"><div className="ad-section-head"><div><h2>Recent support tickets</h2><p>Open a ticket to investigate, approve or resolve it.</p></div><Link className="ad-secondary" to="/">All tickets <ArrowUpRight size={15}/></Link></div><div className="ad-table-wrap"><table><thead><tr><th>Ticket</th><th>Issue</th><th>Priority</th><th>Status</th></tr></thead><tbody>{tickets.map(t=><tr key={t.id}><td><Link className="ad-link" to={`/tickets/${t.id}`}>#{t.id} · {t.customer}</Link></td><td>{t.issue}</td><td><Pill value={t.priority}/></td><td><Pill value={t.status}/></td></tr>)}</tbody></table>{!tickets.length&&<Empty text="No support tickets yet."/>}</div></div>:
            tab==="incidents"?<div className="ad-content"><div className="ad-section-head"><div><h2>Recent incidents</h2><p>Review investigations and verify resolutions in the incident workspace.</p></div><Link className="ad-secondary" to="/incidents">All incidents <ArrowUpRight size={15}/></Link></div><div className="ad-table-wrap"><table><thead><tr><th>Incident</th><th>Service</th><th>Severity</th><th>Status</th><th>Memory</th></tr></thead><tbody>{incidents.map(i=><tr key={i.id}><td><Link className="ad-link" to={`/incidents?incident=${i.id}`}>{i.title}</Link></td><td>{i.service}</td><td><Pill value={i.severity}/></td><td><Pill value={i.status}/></td><td><Pill value={i.memory_status}/></td></tr>)}</tbody></table>{!incidents.length&&<Empty text="No incidents recorded yet."/>}</div></div>:
            tab==="memory"?<div className="ad-content"><div className="ad-section-head"><div><h2>Incident memory</h2><p>Monitor retention status without exposing API keys.</p></div><Link className="ad-secondary" to="/incidents">Open incidents <ArrowUpRight size={15}/></Link></div><div className="ad-memory"><strong>{overview.memory.provider==="hindsight"?"Hindsight configured":"Local persistent memory"}</strong><p>{overview.memory.provider==="hindsight"?"The configured provider is Hindsight; per-incident sync results show actual retention.":"Hindsight is not configured. Verified incidents remain stored locally."}</p></div><div className="ad-memory-grid">{["hindsight_retained","local_retained","pending_sync","sync_failed","not_retained"].map(s=><div key={s}><Pill value={s}/><strong>{overview.memory.by_status[s]??0}</strong></div>)}</div><h3>Recent memory records</h3><div className="ad-table-wrap"><table><thead><tr><th>Incident</th><th>Status</th><th>Memory state</th></tr></thead><tbody>{incidents.map(i=><tr key={i.id}><td><Link className="ad-link" to={`/incidents?incident=${i.id}`}>{i.title}</Link></td><td><Pill value={i.status}/></td><td><Pill value={i.memory_status}/></td></tr>)}</tbody></table>{!incidents.length&&<Empty text="No memory records yet."/>}</div></div>:
            <div className="ad-content"><div className="ad-section-head"><div><h2>Administration audit log</h2><p>Recent account creations and permission changes.</p></div></div><div className="ad-table-wrap"><table><thead><tr><th>Time</th><th>Administrator</th><th>Action</th><th>Account</th><th>Changes</th></tr></thead><tbody>{audit.map(a=><tr key={a.id}><td>{dateLabel(a.created_at)}</td><td>{a.actor}</td><td>{readable(a.action)}</td><td>{a.target}</td><td>{Object.entries(a.changes).map(([k,v])=><div key={k}>{readable(k)}: {typeof v==="object"?`${readable(v.from)} → ${readable(v.to)}`:readable(v)}</div>)}</td></tr>)}</tbody></table>{!audit.length&&<Empty text="No admin changes have been recorded yet."/>}</div></div>}
        </section>
    </main></div>;
}
