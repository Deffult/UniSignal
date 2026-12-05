import L from "leaflet";
import { MapContainer, Rectangle, Tooltip } from "react-leaflet";
import type { Building } from "../types";
import { HC } from "./ui";

/** Campus plan drawn in simple coordinates (metres). No real-world tiles are loaded. */
export default function CampusMap({ buildings, width, height, selected, onSelect }: { buildings: Building[]; width: number; height: number; selected?: number; onSelect: (id: number) => void }) {
  return (
    <div dir="ltr"><MapContainer key={`${width}x${height}`} crs={L.CRS.Simple} bounds={[[0, 0], [height, width]]} maxBounds={[[-height * 0.25, -width * 0.25], [height * 1.25, width * 1.25]]} maxBoundsViscosity={0.8} minZoom={-1.5} maxZoom={1.5} zoomSnap={0.25} attributionControl={false} style={{ height: 420 }} className="rounded-lg border border-slate-300" scrollWheelZoom={false}>
      <Rectangle bounds={[[0, 0], [height, width]]} pathOptions={{ color: "#94a3b8", weight: 1, fillColor: "#f1f5f9", fillOpacity: 1 }} />
      {buildings.map((b) => (
        <Rectangle key={b.id} bounds={[[height - (b.y + b.h), b.x], [height - b.y, b.x + b.w]]}
          pathOptions={{ color: selected === b.id ? "#1e293b" : "#475569", weight: selected === b.id ? 4 : 1.5, fillColor: HC[b.health.label], fillOpacity: 0.75 }}
          eventHandlers={{ click: () => onSelect(b.id) }}>
          <Tooltip permanent direction="center" className="!bg-transparent !border-0 !shadow-none font-semibold">{b.code}{b.active_incidents ? ` · ${b.active_incidents}` : ""}</Tooltip>
        </Rectangle>
      ))}
    </MapContainer></div>
  );
}
