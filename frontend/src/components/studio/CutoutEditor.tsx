import { useRef, useState, type PointerEvent } from "react";
import { useUploadProducts } from "@/lib/hooks";
import type { Product } from "@/lib/types";

type Point = [number, number];
type Stroke = { restore: boolean; width: number; points: Point[] };

async function load(url: string) {
  const image = new Image();
  image.crossOrigin = "anonymous";
  image.src = url;
  await image.decode();
  return image;
}

export function CutoutEditor({ product, onChange }: { product: Product; onChange: (p: Product) => void }) {
  const modal = useRef<HTMLDialogElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const layers = useRef<{ base: HTMLImageElement; source: HTMLImageElement } | null>(null);
  const history = useRef<Stroke[]>([]);
  const [restore, setRestore] = useState(false);
  const [width, setWidth] = useState(18);
  const [guide, setGuide] = useState(false);
  const [light, setLight] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [ready, setReady] = useState(false);
  const [changed, setChanged] = useState(false);
  const [error, setError] = useState("");
  const [encoding, setEncoding] = useState(false);
  const save = useUploadProducts(([copy]) => {
    if (copy) { modal.current?.close(); onChange(copy); }
  });
  const busy = encoding || save.isPending;
  const box = product.cutout_box;

  function paint(stroke: Stroke, incremental = false) {
    const ctx = canvas.current!.getContext("2d")!;
    ctx.save();
    ctx.globalCompositeOperation = stroke.restore ? "source-over" : "destination-out";
    ctx.strokeStyle = stroke.restore ? ctx.createPattern(layers.current!.source, "no-repeat")! : "#000";
    ctx.lineWidth = stroke.width;
    ctx.lineJoin = ctx.lineCap = "round";
    ctx.beginPath();
    const points = incremental ? stroke.points.slice(-2) : stroke.points;
    ctx.moveTo(...points[0]);
    if (points.length === 1) ctx.lineTo(points[0][0]+0.01, points[0][1]);
    for (let i = 1; i < points.length; i++) ctx.lineTo(...points[i]);
    ctx.stroke();
    ctx.restore();
  }

  function redraw() {
    const c = canvas.current!;
    const ctx = c.getContext("2d")!;
    ctx.clearRect(0, 0, c.width, c.height);
    ctx.drawImage(layers.current!.base, box?.[0] ?? 0, box?.[1] ?? 0);
    history.current.forEach(s => paint(s));
    setChanged(history.current.length > 0);
  }

  async function open() {
    setReady(false); setError(""); setChanged(false); setRestore(false); setZoom(1); setGuide(false);
    history.current = [];
    modal.current!.showModal();
    try {
      const base = await load(product.cutout_url);
      const source = box ? await load(product.original_url) : base;
      if (!canvas.current || !modal.current?.open) return;
      layers.current = { base, source };
      canvas.current.width = source.naturalWidth;
      canvas.current.height = source.naturalHeight;
      redraw(); setReady(true);
    } catch { setError("Could not open the photo. Refresh the library and try again."); }
  }

  function draw(e: PointerEvent<HTMLCanvasElement>, start: boolean) {
    const c = e.currentTarget;
    if (!ready || busy || !e.isPrimary || (!start && !c.hasPointerCapture(e.pointerId))) return;
    const rect = c.getBoundingClientRect();
    const scale = c.width / rect.width;
    const point: Point = [(e.clientX - rect.left) * scale, (e.clientY - rect.top) * scale];
    if (start) {
      c.setPointerCapture(e.pointerId);
      history.current.push({ restore, width: width * scale, points: [] });
      setChanged(true); setError("");
    }
    const s = history.current.at(-1);
    if (s) { s.points.push(point); paint(s, true); }
  }

  function submit() {
    const c = canvas.current!;
    const pixels = c.getContext("2d")!.getImageData(0,0,c.width,c.height).data;
    let visible = false;
    for (let i=3; i<pixels.length; i+=4) if (pixels[i]>30) { visible=true; break; }
    if (!visible) { setError("Restore part of the product before saving."); return; }
    // A transparent margin keeps nearly rectangular products on the alpha-preserving upload path.
    const out = document.createElement("canvas");
    const pad = Math.ceil(Math.min(c.width,c.height)*.012);
    out.width = Math.max(64,c.width+2*pad); out.height = Math.max(64,c.height+2*pad);
    out.getContext("2d")!.drawImage(c,pad,pad);
    setEncoding(true);
    out.toBlob(blob => {
      setEncoding(false);
      if (!blob || blob.size > 10*1024*1024) { setError("PNG export failed or exceeds 10 MB."); return; }
      save.mutate([new File([blob], product.name+" refined.png", { type:"image/png" })]);
    }, "image/png");
  }

  return <>
    <button type="button" className="text-sm font-semibold text-purple-700 underline" onClick={open}>Refine cutout</button>
    <dialog ref={modal} aria-label="Refine cutout" onCancel={e => { if (busy) e.preventDefault(); }}
      className="m-auto max-h-[94dvh] w-[min(92vw,780px)] rounded-2xl p-5 backdrop:bg-black/60">
      <div className="flex items-center justify-between"><h2 className="text-xl font-semibold">Refine cutout</h2>
        <button type="button" disabled={busy} onClick={() => modal.current?.close()}>Cancel</button></div>
      <p className="my-2 text-sm">{box ? "Erase background or restore details from the original." : "Restore reverses brush edits. Upload a fresh photo to restore missing original details."}</p>
      <fieldset disabled={!ready || busy} className="flex flex-wrap items-center gap-3 text-sm [&_button]:rounded-lg [&_button]:border [&_button]:px-3 [&_button]:py-2 [&_button:disabled]:opacity-50">
        {["Erase","Restore"].map((name,i) => <button type="button" key={name} aria-pressed={restore===!!i}
          className={restore===!!i ? "bg-purple-700 text-white" : ""} onClick={()=>setRestore(!!i)}>{name}</button>)}
        <label>Brush <input className="w-24 align-middle" type="range" min="2" max="90" value={width} onChange={e=>setWidth(+e.target.value)} /></label>
        <button type="button" disabled={!changed} onClick={()=>{history.current.pop();redraw();}}>Undo</button>
        <button type="button" onClick={()=>setLight(!light)}>Switch background</button>
        {box && <label><input type="checkbox" checked={guide} onChange={e=>setGuide(e.target.checked)} /> Show original underneath</label>}
        <label>Zoom <select value={zoom} onChange={e=>setZoom(+e.target.value)}>{[1,2,4].map(n=><option key={n} value={n}>{n}×</option>)}</select></label>
        <div className="w-full overflow-auto rounded-xl border" style={{maxHeight:"52dvh",background:light?"white":"#233047"}}>
          <div className="relative" style={{width:zoom*100+"%"}}>
            {box && guide && <img src={product.original_url} alt="" className="absolute inset-0 h-full w-full pointer-events-none opacity-30" />}
          <canvas ref={canvas} className="relative block w-full touch-none cursor-crosshair"
            onPointerDown={e=>draw(e,true)} onPointerMove={e=>draw(e,false)} />
          </div>
        </div>
        <button type="button" className="bg-purple-700 text-white" disabled={!changed} onClick={submit}>{busy?"Saving…":"Save as new product"}</button>
        <span>Original stays in your library.</span>
      </fieldset>
      {error && <p role="alert">{error}</p>}
    </dialog>
  </>;
}
