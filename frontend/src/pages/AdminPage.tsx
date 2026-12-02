import { useCallback, useEffect, useMemo, useState } from "react";
import { Camera, Check, CircleAlert, CloudUpload, Images, LayoutDashboard, LogOut, Plus, RefreshCw, Search, ShieldCheck, Trash2, Upload, Wifi, X } from "lucide-react";
import { Link } from "react-router-dom";
import { adminApi, clearAdminToken, getAdminToken, setAdminToken, type AdminUser, type Wedding, type Photo, type Device, type UploadJob } from "../lib/adminApi";
import { Logo } from "../components/site/Logo";

type Tab = "overview" | "weddings" | "photos" | "devices" | "uploads";
const tabs: { id: Tab; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard }, { id: "weddings", label: "Weddings", icon: Images }, { id: "photos", label: "Photo library", icon: Camera }, { id: "devices", label: "Devices", icon: Wifi }, { id: "uploads", label: "Upload activity", icon: CloudUpload },
];
const inputClass = "w-full rounded-xl border border-[#ded5c9] bg-white px-3.5 py-3 text-sm text-[#292621] outline-none transition focus:border-[#a85d2d] focus:ring-2 focus:ring-[#c8753d]/15";
const buttonClass = "inline-flex items-center justify-center gap-2 rounded-xl bg-[#292621] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#484139] disabled:cursor-not-allowed disabled:opacity-50";

export default function AdminPage() {
  const [admin, setAdmin] = useState<AdminUser | null>(null);
  const [checking, setChecking] = useState(true);
  const [tab, setTab] = useState<Tab>("overview");
  const [weddings, setWeddings] = useState<Wedding[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [uploads, setUploads] = useState<UploadJob[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [showWeddingForm, setShowWeddingForm] = useState(false);
  const [editing, setEditing] = useState<Wedding | null>(null);
  const [deviceToken, setDeviceToken] = useState("");
  const [showDeviceForm, setShowDeviceForm] = useState(false);
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");

  const selected = weddings.find(w => w.id === selectedId) ?? null;
  const filteredWeddings = useMemo(() => weddings.filter(w => `${w.title} ${w.partner_one} ${w.partner_two} ${w.slug}`.toLowerCase().includes(search.toLowerCase())), [weddings, search]);

  const loadWeddings = useCallback(async () => { const result = await adminApi.weddings(); setWeddings(result.items); setSelectedId(current => current || result.items[0]?.id || ""); }, []);
  const loadSelected = useCallback(async (id: string) => {
    if (!id) { setPhotos([]); setDevices([]); setUploads([]); return; }
    const [p, d, u] = await Promise.all([adminApi.photos(id), adminApi.devices(id), adminApi.uploads(id)]);
    setPhotos(p.items); setDevices(d.items); setUploads(u.items);
  }, []);

  useEffect(() => { let active = true; const token = getAdminToken(); if (!token) { setChecking(false); return; }
    adminApi.me().then(user => { if (active) setAdmin(user); }).catch(() => clearAdminToken()).finally(() => { if (active) setChecking(false); });
    return () => { active = false; };
  }, []);
  useEffect(() => { if (!admin) return; setBusy(true); loadWeddings().catch(e => setError(e.message)).finally(() => setBusy(false)); }, [admin, loadWeddings]);
  useEffect(() => { if (!admin || !selectedId) return; loadSelected(selectedId).catch(e => setError(e.message)); }, [admin, selectedId, loadSelected]);

  async function login(e: React.FormEvent) { e.preventDefault(); setBusy(true); setError(""); try { const result = await adminApi.login(loginEmail, loginPassword); setAdminToken(result.access_token); setAdmin(result.admin); setLoginPassword(""); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }
  function logout() { clearAdminToken(); setAdmin(null); setWeddings([]); setSelectedId(""); }
  async function refresh() { setBusy(true); setError(""); try { await loadWeddings(); if (selectedId) await loadSelected(selectedId); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }
  async function saveWedding(data: FormData) {
  const title = String(data.get("title")).trim();
  const partner_one = String(data.get("partner_one")).trim();
  const partner_two = String(data.get("partner_two")).trim();

  const wedding_date = String(data.get("wedding_date") || "");
  const venue = String(data.get("venue") || "");
  const slug = String(data.get("slug") || "").trim();

  setBusy(true);
  setError("");

  try {
    if (editing) {
      await adminApi.updateWedding(editing.id, {
        title,
        partner_one,
        partner_two,
        wedding_date: wedding_date || null,
        venue: venue || null,
      });

      setNotice("Wedding details updated.");
    } else {
      const created = await adminApi.createWedding({
        title,
        partner_one,
        partner_two,
        wedding_date: wedding_date || null,
        venue: venue || null,
        ...(slug ? { slug } : {}),
      });

      setSelectedId(created.id);
      setNotice("Wedding created successfully.");
    }

    setShowWeddingForm(false);
    setEditing(null);

    await loadWeddings();
  } catch (e) {
    setError((e as Error).message);
  } finally {
    setBusy(false);
  }
}
  async function deleteWedding(w: Wedding) { if (!confirm(`Delete ${w.title} and all its stored photos? This cannot be undone.`)) return; setBusy(true); try { await adminApi.deleteWedding(w.id); setNotice("Wedding deleted."); if (selectedId === w.id) setSelectedId(""); await loadWeddings(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }
  async function uploadFiles(files: FileList | null) { if (!files || !selectedId) return; setBusy(true); setError(""); try { for (const file of Array.from(files)) await adminApi.uploadPhoto(selectedId, file); setNotice(`${files.length} photo(s) uploaded.`); await loadSelected(selectedId); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }
  async function changePhoto(photo: Photo) { try { if (photo.status === "hidden") await adminApi.photoStatus(selectedId, photo.id, "ready"); else await adminApi.photoStatus(selectedId, photo.id, "hidden"); await loadSelected(selectedId); } catch (e) { setError((e as Error).message); } }
  async function removePhoto(photo: Photo) { if (!confirm(`Permanently delete ${photo.original_filename}?`)) return; try { await adminApi.deletePhoto(selectedId, photo.id); await loadSelected(selectedId); } catch (e) { setError((e as Error).message); } }
  async function registerDevice(e: React.FormEvent<HTMLFormElement>) { e.preventDefault(); const fd = new FormData(e.currentTarget); try { const result = await adminApi.createDevice(selectedId, String(fd.get("name")), String(fd.get("device_type")) as "android" | "dslr"); setDeviceToken(result.token); setShowDeviceForm(false); await loadSelected(selectedId); } catch (e) { setError((e as Error).message); } }
  async function revokeDevice(device: Device) { if (!confirm(`Revoke ${device.name}? Its device token will stop working.`)) return; try { await adminApi.revokeDevice(selectedId, device.id); await loadSelected(selectedId); } catch (e) { setError((e as Error).message); } }
  async function retry(job: UploadJob) { try { await adminApi.retryUpload(selectedId, job.id); setNotice("Retry requested. The camera bridge will pick it up on its next heartbeat."); await loadSelected(selectedId); } catch (e) { setError((e as Error).message); } }

  if (checking) return <div className="grid min-h-screen place-items-center bg-[#f8f4ed] text-sm text-[#777168]">Checking admin session…</div>;
  if (!admin) return <main className="grid min-h-screen bg-[#f8f4ed] lg:grid-cols-[1.05fr_.95fr]"><section className="hidden flex-col justify-between bg-[#292621] p-12 text-[#f8f4ed] lg:flex"><Logo light /><div className="max-w-xl"><p className="mb-5 text-xs font-semibold uppercase tracking-[.24em] text-[#d5b58c]">WedSnap / Studio</p><h1 className="text-6xl leading-[1.02]">Every moment,<br/><em className="text-[#d5b58c]">beautifully</em> gathered.</h1><p className="mt-6 max-w-md text-base leading-7 text-[#d9d0c4]">Manage wedding galleries, photographs and connected camera devices from one quiet workspace.</p></div><p className="text-xs text-[#aaa196]">Private workspace · Authorized administrators only</p></section><section className="flex items-center justify-center px-6 py-12"><form onSubmit={login} className="w-full max-w-md"><div className="mb-12 lg:hidden"><Logo/></div><p className="text-xs font-semibold uppercase tracking-[.2em] text-[#a85d2d]">Administrator access</p><h2 className="mt-3 text-5xl">Welcome back.</h2><p className="mt-3 text-sm text-[#777168]">Sign in to manage your WedSnap workspace.</p>{error && <Alert>{error}</Alert>}<label className="mt-9 block text-sm font-semibold">Email address<input className={`${inputClass} mt-2`} type="email" autoComplete="username" value={loginEmail} onChange={e=>setLoginEmail(e.target.value)} required/></label><label className="mt-5 block text-sm font-semibold">Password<input className={`${inputClass} mt-2`} type="password" autoComplete="current-password" value={loginPassword} onChange={e=>setLoginPassword(e.target.value)} required/></label><button className={`${buttonClass} mt-7 w-full py-3`} disabled={busy}>{busy ? "Signing in…" : "Sign in securely"}</button><Link to="/" className="mt-6 block text-center text-sm text-[#777168] hover:text-[#292621]">← Return to WedSnap</Link></form></section></main>;

  return <div className="min-h-screen bg-[#f8f4ed] text-[#292621]"><header className="sticky top-0 z-20 border-b border-[#e7ded2] bg-[#f8f4ed]/95 backdrop-blur"><div className="mx-auto flex max-w-[1440px] items-center justify-between px-5 py-4 lg:px-9"><div className="flex items-center gap-8"><Logo/><span className="hidden border-l border-[#ded5c9] pl-8 text-xs font-semibold uppercase tracking-[.18em] text-[#777168] sm:block">Studio</span></div><div className="flex items-center gap-3"><span className="hidden text-right sm:block"><span className="block text-sm font-semibold">{admin.display_name}</span><span className="block text-xs text-[#777168]">{admin.email}</span></span><button onClick={logout} className="inline-flex items-center gap-2 rounded-xl border border-[#ded5c9] px-3 py-2 text-sm hover:bg-white"><LogOut size={16}/> <span className="hidden sm:inline">Sign out</span></button></div></div></header>
    <div className="mx-auto grid max-w-[1440px] gap-8 px-5 py-8 lg:grid-cols-[230px_minmax(0,1fr)] lg:px-9"><aside className="lg:sticky lg:top-24 lg:h-[calc(100vh-120px)]"><p className="mb-3 px-3 text-[11px] font-bold uppercase tracking-[.18em] text-[#9a9186]">Workspace</p><nav className="flex gap-2 overflow-x-auto lg:flex-col">{tabs.map(item=>{const Icon=item.icon; return <button key={item.id} onClick={()=>setTab(item.id)} className={`flex shrink-0 items-center gap-3 rounded-xl px-3.5 py-3 text-left text-sm font-semibold transition ${tab===item.id?"bg-[#292621] text-white":"text-[#6d675e] hover:bg-white"}`}><Icon size={17}/>{item.label}</button>;})}</nav><div className="mt-8 hidden rounded-2xl border border-[#e4d9ca] bg-[#f1e9de] p-4 lg:block"><ShieldCheck size={19} className="text-[#a85d2d]"/><p className="mt-3 text-sm font-semibold">Private by design</p><p className="mt-1 text-xs leading-5 text-[#777168]">Guest photos are stored in private storage and served through temporary links.</p></div></aside>
    <main className="min-w-0"><div className="mb-7 flex flex-wrap items-end justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-[.2em] text-[#a85d2d]">Studio workspace</p><h1 className="mt-2 text-5xl">{tabs.find(t=>t.id===tab)?.label}</h1><p className="mt-2 text-sm text-[#777168]">A clear view of the moments and galleries in your care.</p></div><button onClick={refresh} className="inline-flex items-center gap-2 rounded-xl border border-[#ded5c9] bg-white px-3.5 py-2.5 text-sm font-semibold hover:bg-[#fdfbf8]" disabled={busy}><RefreshCw size={15} className={busy?"animate-spin":""}/> Refresh</button></div>
    {error && <Alert>{error}<button onClick={()=>setError("")} className="ml-auto"><X size={15}/></button></Alert>}{notice && <div className="mb-5 flex items-center gap-2 rounded-xl border border-[#c8d8c1] bg-[#edf4e9] px-4 py-3 text-sm text-[#40583b]"><Check size={16}/>{notice}<button onClick={()=>setNotice("")} className="ml-auto"><X size={15}/></button></div>}
    {tab==="overview" && <><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><Stat label="Total weddings" value={weddings.length} icon={Images}/><Stat label="Total photographs" value={weddings.length ? "Select a gallery" : 0} icon={Camera}/><Stat label="Connected devices" value={devices.filter(d=>d.status==="online").length} icon={Wifi}/><Stat label="Failed uploads" value={uploads.filter(u=>u.status==="failed").length} icon={CircleAlert}/></div><section className="mt-7 rounded-2xl border border-[#e7ded2] bg-white p-5 sm:p-7"><div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-3xl">Your weddings</h2><p className="mt-1 text-sm text-[#777168]">Select a gallery to manage its photos and devices.</p></div><button className={buttonClass} onClick={()=>{setEditing(null);setShowWeddingForm(true)}}><Plus size={16}/> New wedding</button></div><WeddingList weddings={weddings.slice(0,5)} onSelect={id=>{setSelectedId(id);setTab("photos")}} onEdit={w=>{setEditing(w);setShowWeddingForm(true)}} onDelete={deleteWedding}/></section></>}
    {tab==="weddings" && <section className="rounded-2xl border border-[#e7ded2] bg-white p-5 sm:p-7"><div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-3xl">Wedding galleries</h2><p className="text-sm text-[#777168]">Create and maintain each couple’s gallery.</p></div><button className={buttonClass} onClick={()=>{setEditing(null);setShowWeddingForm(true)}}><Plus size={16}/> Create wedding</button></div><div className="relative mt-5 max-w-sm"><Search className="absolute left-3 top-3 text-[#9a9186]" size={16}/><input className={`${inputClass} pl-9`} placeholder="Search weddings or gallery codes" value={search} onChange={e=>setSearch(e.target.value)}/></div><WeddingList weddings={filteredWeddings} onSelect={id=>{setSelectedId(id);setTab("photos")}} onEdit={w=>{setEditing(w);setShowWeddingForm(true)}} onDelete={deleteWedding}/></section>}
    {tab==="photos" && <section className="rounded-2xl border border-[#e7ded2] bg-white p-5 sm:p-7"><SectionWeddingSelect weddings={weddings} selectedId={selectedId} onChange={setSelectedId}/>{selected && <div className="mt-5 flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-3xl">{selected.title}</h2><p className="text-sm text-[#777168]">{photos.length} photos · <a className="text-[#a85d2d] underline" href={`/wedding/${selected.slug}`} target="_blank">View public gallery</a></p></div><label className={`${buttonClass} cursor-pointer`}><Upload size={16}/> Upload photos<input type="file" accept="image/jpeg,image/png,image/webp" multiple className="hidden" onChange={e=>uploadFiles(e.target.files)}/></label></div>}{!selected && <Empty text="Create a wedding first to manage its photographs."/>}<div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">{photos.map(photo=><article key={photo.id} className="overflow-hidden rounded-xl border border-[#e7ded2]"><div className="aspect-square bg-[#f1ece5]">{photo.thumb_url?<img src={photo.thumb_url} alt={photo.original_filename} className="h-full w-full object-cover"/>:<div className="grid h-full place-items-center text-xs text-[#9a9186]">Preview unavailable</div>}</div><div className="p-3"><p className="truncate text-xs font-semibold">{photo.original_filename}</p><p className="mt-1 text-[11px] text-[#777168]">{photo.status} · #{photo.seq}</p><div className="mt-3 flex gap-2"><button onClick={()=>changePhoto(photo)} className="flex-1 rounded-lg border border-[#ded5c9] px-2 py-1.5 text-xs">{photo.status==="hidden"?"Show":"Hide"}</button><button onClick={()=>removePhoto(photo)} aria-label="Delete photo" className="rounded-lg border border-[#ead1ca] px-2 py-1.5 text-[#a34735]"><Trash2 size={14}/></button></div></div></article>)}</div>{selected && photos.length===0 && <Empty text="No photos uploaded to this gallery yet."/>}</section>}
    {tab==="devices" && <section className="rounded-2xl border border-[#e7ded2] bg-white p-5 sm:p-7"><SectionWeddingSelect weddings={weddings} selectedId={selectedId} onChange={setSelectedId}/>{selected && <><div className="mt-5 flex items-center justify-between"><div><h2 className="text-3xl">Camera devices</h2><p className="text-sm text-[#777168]">{selected.title}</p></div><button className={buttonClass} onClick={()=>setShowDeviceForm(true)}><Plus size={16}/> Register device</button></div><div className="mt-5 space-y-3">{devices.map(d=><div key={d.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e7ded2] p-4"><div><p className="font-semibold">{d.name}</p><p className="text-xs capitalize text-[#777168]">{d.device_type} · {d.status} · {d.uploaded_count} uploaded · {d.failed_jobs} failed</p>{d.last_error&&<p className="mt-1 text-xs text-[#a34735]">{d.last_error}</p>}</div>{d.status!=="revoked"&&<button onClick={()=>revokeDevice(d)} className="rounded-lg border border-[#ead1ca] px-3 py-2 text-xs font-semibold text-[#a34735]">Revoke</button>}</div>)}{devices.length===0&&<Empty text="No devices registered for this wedding."/>}</div></>}{!selected&&<Empty text="Select a wedding to manage its devices."/>}</section>}
    {tab==="uploads" && <section className="rounded-2xl border border-[#e7ded2] bg-white p-5 sm:p-7"><SectionWeddingSelect weddings={weddings} selectedId={selectedId} onChange={setSelectedId}/>{selected&&<><h2 className="mt-5 text-3xl">Upload activity</h2><p className="text-sm text-[#777168]">{selected.title} · {uploads.length} recent jobs</p><div className="mt-5 space-y-3">{uploads.map(job=><div key={job.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e7ded2] p-4"><div><p className="text-sm font-semibold">{job.original_filename}</p><p className="text-xs text-[#777168]">{job.device_name??"Unknown device"} · {job.status} · {job.attempts} attempts</p>{job.error_message&&<p className="mt-1 text-xs text-[#a34735]">{job.error_message}</p>}</div>{job.status==="failed"&&<button onClick={()=>retry(job)} className="rounded-lg border border-[#ded5c9] px-3 py-2 text-xs font-semibold">Request retry</button>}</div>)}{uploads.length===0&&<Empty text="No camera upload jobs recorded yet."/>}</div></>}{!selected&&<Empty text="Select a wedding to view upload activity."/>}</section>}
    </main></div>
    {showWeddingForm&&<Modal title={editing?"Edit wedding":"Create a wedding"} onClose={()=>{setShowWeddingForm(false);setEditing(null)}}><form action={saveWedding} className="space-y-3"><Field label="Wedding title" name="title" defaultValue={editing?.title} required/><div className="grid grid-cols-2 gap-3"><Field label="Partner one" name="partner_one" defaultValue={editing?.partner_one} required/><Field label="Partner two" name="partner_two" defaultValue={editing?.partner_two} required/></div><Field label="Wedding date" name="wedding_date" type="date" defaultValue={editing?.wedding_date??""}/><Field label="Venue" name="venue" defaultValue={editing?.venue??""}/>{!editing&&<Field label="Gallery code (optional)" name="slug" placeholder="e.g. vinutha-mayuresh"/>}<div className="flex justify-end gap-2 pt-3"><button type="button" onClick={()=>setShowWeddingForm(false)} className="rounded-xl border border-[#ded5c9] px-4 py-2 text-sm">Cancel</button><button className={buttonClass} disabled={busy}>{editing?"Save changes":"Create wedding"}</button></div></form></Modal>}
    {showDeviceForm&&<Modal title="Register camera device" onClose={()=>setShowDeviceForm(false)}><form onSubmit={registerDevice} className="space-y-4"><Field label="Device name" name="name" placeholder="Main photographer laptop" required/><label className="block text-sm font-semibold">Device type<select className={`${inputClass} mt-1`} name="device_type"><option value="android">Android</option><option value="dslr">DSLR bridge</option></select></label><div className="flex justify-end gap-2"><button type="button" onClick={()=>setShowDeviceForm(false)} className="rounded-xl border border-[#ded5c9] px-4 py-2 text-sm">Cancel</button><button className={buttonClass}>Register device</button></div></form></Modal>}
    {deviceToken&&<Modal title="Save this device token" onClose={()=>setDeviceToken("")}><div className="rounded-xl border border-[#ead7bd] bg-[#fbf4e9] p-4"><p className="text-sm">This secret is shown only once. Copy it now and store it securely on the camera bridge.</p><code className="mt-3 block break-all text-xs">{deviceToken}</code><button className={`${buttonClass} mt-4`} onClick={()=>navigator.clipboard.writeText(deviceToken)}>Copy token</button></div></Modal>}
  </div>;
}

function Alert({children}:{children:React.ReactNode}) { return <div role="alert" className="my-4 flex items-center gap-2 rounded-xl border border-[#e7c8bf] bg-[#fbefeb] px-4 py-3 text-sm text-[#963f31]">{children}</div>; }
function Stat({label,value,icon:Icon}:{label:string;value:string|number;icon:typeof LayoutDashboard}) { return <div className="rounded-2xl border border-[#e7ded2] bg-white p-5"><div className="flex items-center justify-between text-[#a85d2d]"><span className="text-xs font-semibold uppercase tracking-wider text-[#777168]">{label}</span><Icon size={18}/></div><p className="mt-5 text-3xl font-semibold">{value}</p></div>; }
function Empty({text}:{text:string}) { return <div className="mt-6 rounded-xl border border-dashed border-[#ded5c9] px-5 py-10 text-center text-sm text-[#777168]">{text}</div>; }
function WeddingList({weddings,onSelect,onEdit,onDelete}:{weddings:Wedding[];onSelect:(id:string)=>void;onEdit:(w:Wedding)=>void;onDelete:(w:Wedding)=>void}) { return <div className="mt-5 divide-y divide-[#eee7de]">{weddings.map(w=><div key={w.id} className="flex flex-wrap items-center justify-between gap-3 py-4"><div><p className="font-semibold">{w.title}</p><p className="text-xs text-[#777168]">{w.partner_one} & {w.partner_two} · /{w.slug} · {w.is_active?"Active":"Inactive"}</p></div><div className="flex flex-wrap gap-2"><button onClick={()=>onSelect(w.id)} className="rounded-lg bg-[#f1e9de] px-3 py-2 text-xs font-semibold">Manage</button><button onClick={()=>onEdit(w)} className="rounded-lg border border-[#ded5c9] px-3 py-2 text-xs font-semibold">Edit</button><button onClick={()=>onDelete(w)} className="rounded-lg border border-[#ead1ca] px-3 py-2 text-xs font-semibold text-[#a34735]">Delete</button></div></div>)}{weddings.length===0&&<Empty text="No weddings yet. Create your first gallery to get started."/>}</div>; }
function SectionWeddingSelect({weddings,selectedId,onChange}:{weddings:Wedding[];selectedId:string;onChange:(id:string)=>void}) { return <label className="block max-w-md text-xs font-bold uppercase tracking-wider text-[#777168]">Choose wedding<select className={`${inputClass} mt-2 normal-case tracking-normal`} value={selectedId} onChange={e=>onChange(e.target.value)}><option value="">Select a gallery</option>{weddings.map(w=><option key={w.id} value={w.id}>{w.title} · {w.slug}</option>)}</select></label>; }
function Modal({title,children,onClose}:{title:string;children:React.ReactNode;onClose:()=>void}) { return <div className="fixed inset-0 z-40 grid place-items-center overflow-y-auto bg-[#201d19]/45 p-4"><section className="my-8 w-full max-w-lg rounded-2xl bg-[#fffdf9] p-6 shadow-2xl"><div className="mb-5 flex items-center justify-between"><h2 className="text-3xl">{title}</h2><button onClick={onClose} aria-label="Close"><X/></button></div>{children}</section></div>; }
function Field({label,name,defaultValue,placeholder,type="text",required}:{label:string;name:string;defaultValue?:string;placeholder?:string;type?:string;required?:boolean}) { return <label className="block text-sm font-semibold">{label}<input className={`${inputClass} mt-1`} name={name} type={type} defaultValue={defaultValue} placeholder={placeholder} required={required}/></label>; }
