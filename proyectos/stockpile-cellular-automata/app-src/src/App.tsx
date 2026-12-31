/** El visor y los cortes comparten la selección temporal del acopio. */

import { useCallback, useEffect, useMemo, useState } from "react";

import type { ColourMapId } from "./colormaps";
import { colourMap, sample } from "./colormaps";
import { HeightReconciliation } from "./components/HeightReconciliation";
import { OrthogonalView } from "./components/OrthogonalViews";
import { Playback, SPEED_OPTIONS } from "./components/Playback";
import type { WeekOption } from "./components/Playback";
import { Stockpile3D } from "./components/Stockpile3D";
import type { FramesIndex, LoadedRange } from "./frames";
import { clampRange, loadIndex, loadRange } from "./frames";
import { formatNumber } from "./theme";
import type { SizeUnit } from "./units";
import { DEFAULT_SIZE_UNIT, SIZE_UNITS, formatSize } from "./units";

const FRAMES_BASE = "./frames";
const DEFAULT_FRAMES_PER_SECOND = 5;
const DEFAULT_EXAGGERATION = 1.6;
const COLOUR_MAP_ID: ColourMapId = "rdylgn";
const INITIAL_RANGE_DAYS = 14;
const INITIAL_START_OFFSET_DAYS = 30;

export function App(): JSX.Element {
  const [index, setIndex] = useState<FramesIndex | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadIndex(FRAMES_BASE)
      .then(setIndex)
      .catch((cause: Error) => setError(cause.message));
  }, []);

  if (error) {
    return (
      <main className="loading">
        <h1>No fue posible cargar el acopio</h1>
        <p>{error}</p>
      </main>
    );
  }

  if (!index) {
    return (
      <main className="loading">
        <h1>Carga del calendario...</h1>
      </main>
    );
  }

  return <Viewer index={index} />;
}

function Viewer({ index }: { index: FramesIndex }): JSX.Element {
  const days = useMemo(() => index.days.map((day) => day.date), [index]);
  const initialStart = Math.min(INITIAL_START_OFFSET_DAYS, Math.max(0, days.length - 1));
  const [fromDay, setFromDay] = useState(days[initialStart] ?? "");
  const [toDay, setToDay] = useState(
    days[Math.min(initialStart + INITIAL_RANGE_DAYS - 1, days.length - 1)] ?? "",
  );
  const [range, setRange] = useState<LoadedRange | null>(null);
  const [loading, setLoading] = useState(true);
  const [rangeError, setRangeError] = useState<string | null>(null);

  const [frameIndex, setFrameIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [framesPerSecond, setFramesPerSecond] = useState(DEFAULT_FRAMES_PER_SECOND);
  const [exaggeration, setExaggeration] = useState(DEFAULT_EXAGGERATION);
  const [showFeeders, setShowFeeders] = useState(true);
  const [sizeUnit, setSizeUnit] = useState<SizeUnit>(DEFAULT_SIZE_UNIT);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setRangeError(null);
    setRange(null);
    setFrameIndex(0);

    loadRange(FRAMES_BASE, index, fromDay, toDay)
      .then((loaded) => {
        if (cancelled) {
          return;
        }

        setRange(loaded);
        setFrameIndex(0);
      })
      .catch((cause: Error) => {
        if (!cancelled) {
          setRangeError(cause.message);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [index, fromDay, toDay]);

  const frameCount = range?.frames.length ?? 0;

  /*
   * La animacion recorre el periodo una vez y se detiene en el ultimo cuadro.
   *
   * Antes volvia al principio indefinidamente con un modulo. Un acopio en bucle
   * confunde: la transicion del ultimo cuadro al primero es un salto de varios
   * dias que se lee como un cambio brusco del acopio, y sin final no hay forma
   * de saber que se vio el periodo completo.
   */
  useEffect(() => {
    if (!playing || frameCount === 0) {
      return;
    }

    const timer = window.setInterval(() => {
      setFrameIndex((current) => {
        if (current >= frameCount - 1) {
          setPlaying(false);

          return frameCount - 1;
        }

        return current + 1;
      });
    }, 1000 / framesPerSecond);

    return () => window.clearInterval(timer);
  }, [playing, framesPerSecond, frameCount]);

  /*
   * Pulsar reproducir con la animacion terminada la reinicia desde el principio
   * en lugar de quedarse clavada en el ultimo cuadro sin avanzar.
   */
  const togglePlay = useCallback(() => {
    setPlaying((current) => {
      if (!current && frameIndex >= frameCount - 1) {
        setFrameIndex(0);
      }

      return !current;
    });
  }, [frameIndex, frameCount]);

  const handleFromDay = useCallback(
    (day: string) => {
      setPlaying(false);
      setFromDay(day);
      setToDay((current) => clampRange(index, day, current < day ? day : current));
    },
    [index],
  );

  const handleToDay = useCallback(
    (day: string) => {
      setPlaying(false);
      setToDay(clampRange(index, fromDay, day));
    },
    [index, fromDay],
  );

  const handleWeek = useCallback(
    (week: WeekOption) => {
      setPlaying(false);
      setFromDay(week.fromDay);
      setToDay(week.toDay);
    },
    [],
  );

  const frame = range?.frames[Math.min(frameIndex, frameCount - 1)];
  const [minSize, maxSize] = index.sizeRangeIn;
  const activeFrame = Math.min(frameIndex, Math.max(frameCount - 1, 0));
  const activeTimestamp = range?.timestamps[activeFrame] ?? "–";
  const activeApex = range?.apexHeightM[activeFrame];
  const activeInventory = range?.inventoryKt[activeFrame];

  const grid = index.grid;
  const firstDay = index.days[0]?.date ?? "";
  const lastDay = index.days[index.days.length - 1]?.date ?? "";

  return (
    <div className="app-shell">
      <header className="lab-bar">
        <h1>
          <svg viewBox="0 0 44 38" width="40" aria-hidden="true">
            <path d="M2 33 18 11h8l16 22M11 33l11-15 11 15M2 5h21v3" stroke="currentColor" strokeWidth="3.5" fill="none" />
          </svg>
          Acopio 3D
        </h1>
        <div className="sub">Autómata celular de un acopio de mineral<br />Escenario sintético de {index.days.length} días</div>
        <div className="clock"><small>Fecha y hora</small><strong>{activeTimestamp}</strong></div>
        <div className="actions">
          <button className="play" onClick={togglePlay} disabled={loading || !frameCount}>
            {playing ? "Pausar" : "Iniciar"}
          </button>
          <select aria-label="Velocidad de reproducción" value={framesPerSecond}
            onChange={event => setFramesPerSecond(Number(event.target.value))}>
            {SPEED_OPTIONS.map(option => (
              <option key={option.framesPerSecond} value={option.framesPerSecond}>
                {option.framesPerSecond} cuadros/s
              </option>
            ))}
          </select>
          <button disabled={!frameCount} onClick={() => { setPlaying(false); setFrameIndex(0); }}>
            Reiniciar
          </button>
        </div>
      </header>
      <main className="studio-main">
        {rangeError ? <p className="range-error" role="alert">{rangeError}</p> : null}
        {range && range.discardedKt > 0.5 ? (
          <p className="range-notice"><strong>{formatNumber(range.discardedKt, 1)} kt fuera del balance del modelo.</strong> En este período, el ingreso neto de mineral supera la capacidad disponible en la grilla.</p>
        ) : null}
        {range && range.invalidDays.length > 0 ? (
          <p className="range-error"><strong>{range.invalidDays.length} días fuera del dominio físico.</strong> En ellos la superficie alcanza un límite de diseño o de grilla.</p>
        ) : null}

        <section className="workspace-grid">
          <figure className="visual-workspace lab-fig">
            <figcaption className="panel-heading">
              <strong>Geometría del acopio</strong>
              <span>Retícula de {grid.nEast} × {grid.nNorth} × {grid.nVertical} celdas</span>
            </figcaption>
            <section className="stage">
              {frame ? (
                <Stockpile3D index={index} frame={frame} width={1320} height={720}
                  verticalExaggeration={exaggeration} showFeeders={showFeeders}
                  colourMapId={COLOUR_MAP_ID} />
              ) : <Placeholder width={1320} height={720} loading={loading} />}
            </section>
            <dl className="metric-grid">
              <Metric label="Altura del ápice" value={activeApex?.toFixed(1) ?? "–"} unit="m" />
              <Metric label="Inventario" value={activeInventory?.toFixed(1) ?? "–"} unit="kt" />
              <Metric label="Cuadro" value={frameCount ? String(activeFrame + 1) : "–"} unit={frameCount ? "de " + frameCount : ""} />
              <Metric label="Paso temporal" value={String(index.frameIntervalMinutes)} unit="min" />
            </dl>
            {range && frameCount > 0 && (
              <InventoryTrace range={range} position={activeFrame}
                onChange={value => { setPlaying(false); setFrameIndex(value); }} />
            )}
          </figure>

          <aside className="control-rail">
            <section className="rail-card">
              <h2>Período de simulación</h2>
              <p className="dates">{firstDay} a {lastDay}</p>
              <Playback days={days} fromDay={fromDay} toDay={toDay}
                loading={loading} onFromDayChange={handleFromDay}
                onToDayChange={handleToDay} onWeekChange={handleWeek} />
            </section>
            <section className="rail-card stage-options">
              <h2 className="rail-title">Visualización</h2>
              <label>
                Exageración vertical
                <input aria-label="Exageración vertical" type="range" min={1} max={2} step={0.2} value={exaggeration}
                  onChange={(event) => setExaggeration(Number(event.target.value))} />
                <span>{exaggeration.toFixed(1)}×</span>
              </label>
              <label className="checkbox toggle-row">
                <input type="checkbox" checked={showFeeders}
                  onChange={(event) => setShowFeeders(event.target.checked)} />
                Mostrar correa y alimentadores
              </label>
              <label>
                Unidad de tamaño
                <select value={sizeUnit} onChange={(event) => setSizeUnit(event.target.value as SizeUnit)}>
                  {SIZE_UNITS.map((unit) => (
                    <option key={unit.id} value={unit.id}>{unit.label}</option>
                  ))}
                </select>
              </label>
              <div className="legend">
                <span className="legend-title">Tamaño característico de partícula</span>
                <div className="legend-ramp">
                  {Array.from({ length: 40 }, (_, position) => (
                    <span key={position} style={{ background: sample(colourMap(COLOUR_MAP_ID), position / 39) }} />
                  ))}
                </div>
                <span className="legend-min">Fino {formatSize(minSize, sizeUnit)}</span>
                <span className="legend-max">Grueso {formatSize(maxSize, sizeUnit)}</span>
              </div>
            </section>

            <section className="rail-card spatial-key">
              <h2 className="rail-title">Alimentación y descarga</h2>
              <div className="key-row"><i className="key-line conveyor" /><span><strong>Correa de alimentación</strong><small>{index.conveyor?.inclinationDeg ?? 15}° de inclinación. Estructura fija, con descarga {(index.conveyor?.dischargeClearanceM ?? 1.32).toFixed(2)} m sobre la cota de diseño.</small></span></div>
              <div className="key-row"><i className="key-line feeders-a" /><span><strong>Alimentadores A</strong><small>Recuperación de mineral para la línea 1.</small></span></div>
              <div className="key-row"><i className="key-line feeders-b" /><span><strong>Alimentadores B</strong><small>Recuperación de mineral para la línea 2.</small></span></div>
              <p>La correa deposita mineral sobre la pila. Los alimentadores extraen desde la base y pueden quedar desplazados respecto del punto de descarga.</p>
            </section>
          </aside>
        </section>

        <section className="diagnostic-section">
          <header className="section-heading">
            <h2>Cortes del modelo</h2>
            <p>En planta podemos seguir la segregación y los conos de extracción. Los cortes verticales muestran las capas que quedan bajo la superficie.</p>
          </header>
          <div className="planes">
            <ViewPanel title="Planta X–Y" caption="Segregación y conos de extracción">
              {frame ? <OrthogonalView index={index} frame={frame} plane="plan" width={520} height={360} showFeeders={showFeeders} colourMapId={COLOUR_MAP_ID} /> : <Placeholder width={520} height={360} loading={loading} />}
            </ViewPanel>
            <ViewPanel title="Corte X–Z" caption="Estratificación sobre el eje rotado">
              {frame ? <OrthogonalView index={index} frame={frame} plane="sectionEast" width={520} height={360} showFeeders={showFeeders} colourMapId={COLOUR_MAP_ID} /> : <Placeholder width={520} height={360} loading={loading} />}
            </ViewPanel>
            <ViewPanel title="Corte Y–Z" caption="Zona viva sobre los alimentadores">
              {frame ? <OrthogonalView index={index} frame={frame} plane="sectionNorth" width={520} height={360} showFeeders={showFeeders} colourMapId={COLOUR_MAP_ID} /> : <Placeholder width={520} height={360} loading={loading} />}
            </ViewPanel>
          </div>
        </section>

        {range ? <section className="reconciliation-section">
          <header className="section-heading">
            <h2>Reconciliación con el sensor de altura</h2>
            <p>Al seleccionar un instante en el gráfico, la vista tridimensional y los tres cortes se desplazan al mismo cuadro.</p>
          </header>
          <div className="reconciliation-grid">
            <HeightReconciliation range={range} frameIndex={frameIndex}
              designHeightM={index.designHeightM ?? null} onFrameChange={value => { setPlaying(false); setFrameIndex(value); }} />
          </div>
          {range.reconciliation === null ? (
            <p className="range-notice">
              El archivo no incluye series de reconciliación. Podemos regenerar los cuadros con{" "}
              <code>uv run stockpile-frames</code> para obtenerlas.
            </p>
          ) : null}
        </section> : null}
      </main>
      <footer className="brand-footer">
        <a href="../">← Volver al proyecto</a>
        <span>NERDYMINER / DATOS Y EQUIPOS SINTÉTICOS</span>
      </footer>
    </div>
  );
}

function InventoryTrace({ range, position, onChange }: {
  range: LoadedRange;
  position: number;
  onChange: (position: number) => void;
}): JSX.Element {
  const trace = useMemo(() => {
    const values = range.inventoryKt;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min;
    const y = values.map(value => span ? 92 - (value - min) * 84 / span : 50);
    const step = 1000 / Math.max(1, values.length - 1);
    const points = y.map((value, i) => (i * step) + "," + value).join(" ");
    return { min, max, points, y, step };
  }, [range]);
  const last = range.timestamps.length - 1;

  return (
    <section className="trace">
      <div className="panel-heading">
        <h2>Inventario de mineral</h2>
        <span>{trace.min.toFixed(1)} a {trace.max.toFixed(1)} kt</span>
      </div>
      <div className="plot">
        <svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
          <polygon points={"0,100 " + trace.points + " 1000,100"} fill="#dde6ce" />
          <polyline points={trace.points} fill="none" stroke="#215c4a" strokeWidth="2" vectorEffect="non-scaling-stroke" />
        </svg>
        <i style={{ left: (position * trace.step / 10) + "%" }}>
          <b style={{ top: trace.y[position] + "%" }} />
        </i>
        <input aria-label="Cuadro de la simulación" type="range" min={0} max={last}
          value={position} aria-valuetext={range.timestamps[position]}
          onChange={event => onChange(Number(event.target.value))} />
      </div>
      <div className="trace-times">
        <span>{range.timestamps[0]}</span>
        <button disabled={!position} aria-label="Cuadro anterior" onClick={() => onChange(position - 1)}>←</button>
        <button disabled={position === last} aria-label="Cuadro siguiente" onClick={() => onChange(position + 1)}>→</button>
        <span>{range.timestamps[last]}</span>
      </div>
    </section>
  );
}

function Metric({ label, value, unit }: { label: string; value: string; unit: string }): JSX.Element {
  return <div className="metric"><dt>{label}</dt><dd>{value}<small>{unit}</small></dd></div>;
}

function ViewPanel({
  title,
  caption,
  children,
}: {
  title: string;
  caption: string;
  children: React.ReactNode;
}): JSX.Element {
  return (
    <figure className="view-panel">
      <figcaption>
        <strong>{title}</strong>
        <span>{caption}</span>
      </figcaption>
      {children}
    </figure>
  );
}

function Placeholder({
  width,
  height,
  loading,
}: {
  width: number;
  height: number;
  loading: boolean;
}): JSX.Element {
  return (
    <div className="placeholder" style={{ width: "100%", aspectRatio: `${width} / ${height}` }}>
      {loading ? "Carga de cuadros..." : "Sin datos para el rango"}
    </div>
  );
}

export default App;
