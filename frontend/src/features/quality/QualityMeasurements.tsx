import { useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { apiRequestLive, type ApiErrorEnvelope } from "@/lib/api/client";
import { scopeFromSearch, scopeQuery } from "./qualityFilters";

type Entry = { id:string; measured_on:string; value:string; notes:string; superseded:boolean; assessment:string };
type Definition = { id:string; department_id:string; department:string; code:string; version:number; name:string; description:string; unit:string; target_kind:string; lower_target:string|null; upper_target:string|null; is_synthetic:boolean; status:string; approval_reference:string|null; entries:Entry[]; active_count:number };
type Report = { definitions:Definition[]; departments:{id:string;name:string}[]; permissions:Record<string,boolean>; date_from:string; date_to:string };
const inputClass="mt-1 block w-full rounded border bg-background p-2";

export function QualityMeasurements() {
 const [search,setSearch]=useSearchParams(); const scope=scopeFromSearch(search);
 const [report,setReport]=useState<Report|null>(null), [error,setError]=useState(""), [loading,setLoading]=useState(true), [revision,setRevision]=useState(0);
 const [operation,setOperation]=useState(""), [selected,setSelected]=useState<Definition|null>(null), [correction,setCorrection]=useState<Entry|null>(null), [saving,setSaving]=useState(false), [notice,setNotice]=useState("");
 const key=useRef({body:"",key:""}); const query=scopeQuery(scope).toString();
 useEffect(()=>{const controller=new AbortController();setLoading(true);setReport(null);setError("");apiRequestLive<Report>(`/quality/measurements/?${query}`,{signal:controller.signal}).then(r=>setReport(r.data)).catch((e:ApiErrorEnvelope)=>{if(!controller.signal.aborted)setError(e.error?.message??"Unable to load measurements.");}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});return()=>controller.abort();},[query,revision]);
 const begin=(op:string,definition:Definition|null=null,entry:Entry|null=null)=>{setOperation(op);setSelected(definition);setCorrection(entry);setError("");setNotice("");key.current={body:"",key:""};};
 async function save(event:FormEvent<HTMLFormElement>) {
  event.preventDefault();setSaving(true);setError("");
  const fields=Object.fromEntries(new FormData(event.currentTarget).entries());
  const payload:Record<string,unknown>={...fields,operation};
  if(operation==="configure") { payload.is_synthetic=selected?.is_synthetic || fields.is_synthetic==="on"; payload.lower_target=fields.lower_target||null;payload.upper_target=fields.upper_target||null; }
  else {payload.definition_id=selected?.id;if(operation==="record")payload.supersedes_id=correction?.id??null;}
  const body=JSON.stringify(payload);if(key.current.body!==body)key.current={body,key:crypto.randomUUID()};
  try {await apiRequestLive("/quality/measurements/",{method:"POST",headers:{"Idempotency-Key":key.current.key},body});setOperation("");setNotice("Saved. Historical versions and corrected entries remain available.");setRevision(v=>v+1);}
  catch(e) {const err=e as ApiErrorEnvelope;setError([err.error?.message??"Unable to save.",JSON.stringify(err.error?.field_errors??err.error?.details??"")].join(" "));}
  finally {setSaving(false);}
 }
 function filter(name:string,value:string) {setSearch(current=>{const next=new URLSearchParams(current);next.set(name,value);next.set("q_period","custom");return next;});}
 return <section className="space-y-4 rounded-xl border bg-background p-5">
  <h2 className="text-xl font-semibold">Quality measurements and targets</h2>
  <p>Record measured values against versioned, configurable targets. Draft targets are not assessed. Approval requires a separate authorized reviewer and a documented reference.</p>
  <p className="rounded border border-amber-400 bg-amber-50 p-3 text-amber-950">SYNTHETIC labels identify demonstration data. Illustrative target comparisons are not approved clinical targets and must not guide patient care.</p>
  <div className="grid gap-3 sm:grid-cols-3"><label>From<input className={inputClass} type="date" value={scope.date_from} onChange={e=>filter("q_from",e.target.value)}/></label><label>Through<input className={inputClass} type="date" value={scope.date_to} onChange={e=>filter("q_to",e.target.value)}/></label><label>Department<select className={inputClass} value={scope.department_id} onChange={e=>filter("q_department",e.target.value)}><option value="">All authorized departments</option>{report?.departments.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label></div>
  {error&&<p role="alert" className="text-red-700">{error}</p>}{notice&&<p role="status">{notice}</p>}{loading&&<p role="status">Loading measurements…</p>}
  {report?.permissions.configure&&<button className="rounded bg-teal-700 px-4 py-2 text-white" onClick={()=>begin("configure")}>Configure measurement</button>}
  {operation&&report&&<form key={`${operation}-${selected?.id}-${correction?.id}`} onSubmit={save} className="grid gap-3 rounded border p-4 sm:grid-cols-2">
   <h3 className="col-span-full font-semibold">{operation==="configure"?(selected?"Create configuration revision":"Configure measurement"):operation==="approve"?"Approve this target version":correction?"Correct measurement":"Record measurement"}</h3>
   {operation==="configure"?<>
    <label>Department *<select required name="department_id" className={inputClass} defaultValue={selected?.department_id??scope.department_id}>{report.departments.filter(d=>!selected||d.id===selected.department_id).map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
    <label>Code *<input required name="code" pattern="[a-zA-Z0-9_-]+" maxLength={64} readOnly={!!selected} defaultValue={selected?.code} className={inputClass}/></label>
    <label>Name *<input required name="name" maxLength={160} defaultValue={selected?.name} className={inputClass}/></label><label>Unit *<input required name="unit" maxLength={40} defaultValue={selected?.unit} className={inputClass}/></label>
    <label>Description / collection method<textarea name="description" maxLength={4000} defaultValue={selected?.description} className={inputClass}/></label>
    <label>Target type<select name="target_kind" defaultValue={selected?.target_kind??"none"} className={inputClass}><option value="none">No target</option><option value="minimum">Minimum</option><option value="maximum">Maximum</option><option value="range">Range</option></select></label>
    <label>Lower bound (minimum / range only)<input name="lower_target" type="number" step="0.0001" defaultValue={selected?.lower_target??""} className={inputClass}/></label><label>Upper bound (maximum / range only)<input name="upper_target" type="number" step="0.0001" defaultValue={selected?.upper_target??""} className={inputClass}/></label>
    <label><input name="is_synthetic" type="checkbox" defaultChecked={selected?.is_synthetic} disabled={!!selected}/> Synthetic demonstration data</label><p>Local preview configurations are always synthetic. Every revision starts without clinical approval.</p>
   </>:operation==="record"?<>
    <p className="col-span-full">{selected?.name} · version {selected?.version} · {selected?.unit}</p><label>Measurement date *<input required readOnly={!!correction} type="date" name="measured_on" defaultValue={correction?.measured_on??report.date_to} className={inputClass}/></label><label>Measured value *<input required type="number" step="0.0001" name="value" defaultValue={correction?.value} className={inputClass}/></label><label>Notes {correction?"(correction reason required)":""}<textarea name="notes" required={!!correction} maxLength={4000} className={inputClass}/></label>
   </>:<><p className="col-span-full">Approve only against an actual authorized hospital decision. This approval applies to version {selected?.version} of {selected?.name}.</p><label>Approval document reference *<input required name="reference" maxLength={500} className={inputClass}/></label><label>Approval rationale *<textarea required name="rationale" maxLength={4000} className={inputClass}/></label><label className="col-span-full"><input type="checkbox" required/> I confirm this version matches the referenced authorized decision.</label></>}
   <div className="col-span-full flex gap-4"><button disabled={saving} type="submit" className="rounded bg-teal-700 px-4 py-2 text-white">{saving?"Saving…":"Save " + (operation==="approve"?"approval":operation==="configure"?"configuration":"measurement")}</button><button type="button" disabled={saving} onClick={()=>setOperation("")} className="underline">Cancel</button></div>
  </form>}
  {!loading&&report?.definitions.length===0&&<p>No measurements configured in this authorized scope.</p>}
  {!loading&&report?.definitions.map(d=><article key={d.id} className="space-y-3 rounded-xl border p-4">
   <h3 className="font-semibold">{d.is_synthetic?"SYNTHETIC · ":""}{d.name} · version {d.version}</h3><p>{d.department} · {d.unit} · {d.status.toUpperCase()}</p><p>{d.description}</p><p>Target: {d.target_kind==="none"?"Not configured":`${d.target_kind} ${d.lower_target??""}${d.target_kind==="range"?" to ":""}${d.upper_target??""} ${d.unit}`} {d.is_synthetic?"— illustrative only, no clinical approval":d.status==="draft"?"— draft, not assessed":""}</p>{d.approval_reference&&<p>Approval reference: {d.approval_reference}</p>}
   <div className="flex flex-wrap gap-4">{report.permissions.create&&<button className="underline" onClick={()=>begin("record",d)}>Record value</button>}{report.permissions.configure&&<button className="underline" onClick={()=>begin("configure",d)}>Revise configuration</button>}{report.permissions.approve&&!d.is_synthetic&&d.status==="draft"&&<button className="underline" onClick={()=>begin("approve",d)}>Approve target</button>}</div>
   <p>{d.active_count} current measurements in selected period</p><MeasurementPlot definition={d}/>
   <div className="overflow-x-auto"><table className="w-full text-left text-sm"><caption className="sr-only">Measurement evidence for {d.name}</caption><thead><tr>{["Date","Value","Assessment","Notes","Correction"].map(h=><th key={h} className="p-2">{h}</th>)}</tr></thead><tbody>{d.entries.map(e=><tr key={e.id} className={e.superseded?"text-muted-foreground":""}><td className="p-2">{e.measured_on}</td><td className="p-2">{e.value} {d.unit}</td><td className="p-2">{e.superseded?"Superseded — excluded":e.assessment}</td><td className="p-2">{e.notes}</td><td className="p-2">{!e.superseded&&report.permissions.create&&<button className="underline" onClick={()=>begin("record",d,e)}>Correct entry</button>}</td></tr>)}</tbody></table></div>
  </article>)}
 </section>;
}
function MeasurementPlot({definition:d}:{definition:Definition}) {
 const entries=d.entries.filter(e=>!e.superseded);if(!entries.length)return <p>No values in this reporting period.</p>;
 const targets=(d.is_synthetic||d.status==="approved")?[d.lower_target,d.upper_target].filter((v):v is string=>v!==null).map(Number):[];
 const values=[...entries.map(e=>Number(e.value)),...targets];const low=Math.min(...values),high=Math.max(...values),spread=high-low||1;
 const y=(value:number)=>140-(value-low)/spread*110;
 const first=Date.parse(entries[0].measured_on),last=Date.parse(entries[entries.length-1].measured_on);
 const x=(date:string)=>45+(Date.parse(date)-first)/(last-first||1)*680;
 return <figure><svg viewBox="0 0 780 180" role="img" aria-label={`${d.name}: measured values by date; dashed lines are ${d.is_synthetic?"illustrative":"approved"} targets`} className="w-full max-h-60"><text x="0" y="20" fontSize="12">{high}</text><text x="0" y="150" fontSize="12">{low}</text>{targets.map((t,i)=><line key={i} x1="45" x2="725" y1={y(t)} y2={y(t)} stroke="#b45309" strokeDasharray="6 4"/>)}<polyline fill="none" stroke="#0f766e" strokeWidth="2" points={entries.map(e=>`${x(e.measured_on)},${y(Number(e.value))}`).join(" ")}/>{entries.map(e=><circle key={e.id} cx={x(e.measured_on)} cy={y(Number(e.value))} r="4" fill="#0f766e"><title>{e.measured_on}: {e.value} {d.unit}</title></circle>)}<text x="45" y="175" fontSize="12">{entries[0].measured_on}</text><text x="630" y="175" fontSize="12">{entries[entries.length-1].measured_on}</text></svg><figcaption className="text-sm">Measured values (teal); {targets.length?`${d.is_synthetic?"illustrative, unapproved":"approved"} target bounds (dashed amber).`:"no assessed target."} Exact values and corrections are listed below.</figcaption></figure>;
}
