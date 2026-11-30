<template>
  <div ref="container" class="line-chart">
    <div v-if="!points.length && !historicalRecharges.length" class="empty-line">
      {{ emptyText }}
    </div>
    <template v-else-if="width > 0">
      <svg
        :width="width"
        :height="height"
        class="line-chart__svg"
        role="img"
        @pointermove="onPointerMove"
        @pointerleave="activeTarget = null"
      >
        <defs>
          <linearGradient :id="normalGradId" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="rgb(var(--v-theme-primary))" stop-opacity="0.22" />
            <stop offset="100%" stop-color="rgb(var(--v-theme-primary))" stop-opacity="0.01" />
          </linearGradient>
          <linearGradient :id="chargeGradId" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="rgb(var(--v-theme-success))" stop-opacity="0.28" />
            <stop offset="100%" stop-color="rgb(var(--v-theme-success))" stop-opacity="0.03" />
          </linearGradient>
          <clipPath :id="clipId">
            <rect
              :x="pad.left - 8"
              :y="0"
              :width="innerWidth + 16"
              :height="baseline + 8"
            />
          </clipPath>
        </defs>

        <!-- Horizontal gridlines & left Y-axis (balance) -->
        <g class="grid">
          <template v-for="line in gridLines" :key="line.y">
            <line
              :x1="pad.left"
              :x2="width - pad.right"
              :y1="line.y"
              :y2="line.y"
              class="grid-line"
            />
            <text
              :x="pad.left - 8"
              :y="line.y + 4"
              text-anchor="end"
              class="axis-text"
            >
              {{ line.label }}
            </text>
          </template>
        </g>

        <g :clip-path="`url(#${clipId})`">
          <!-- Historical recharge markers (before earliest balance snapshot) -->
          <g v-if="plottedHistorical.length" class="historical-recharges">
            <template v-for="item in plottedHistorical" :key="item.key">
              <line
                :x1="item.x"
                :x2="item.x"
                :y1="pad.top + 12"
                :y2="baseline"
                class="historical-line"
                :class="{ 'historical-line--active': activeTarget?.key === item.key }"
              />
              <circle
                :cx="item.x"
                :cy="baseline"
                :r="activeTarget?.key === item.key ? 5 : 3.5"
                class="dot dot--charge"
              />
              <text
                v-if="item.showBadge"
                :x="item.badgeX"
                :y="pad.top + 4"
                text-anchor="middle"
                class="recharge-badge recharge-badge--muted"
              >
                +{{ formatAmount(item.amount) }}
              </text>
            </template>
          </g>

          <!-- Normal draining area fills -->
          <path
            v-for="(seg, idx) in normalRuns"
            :key="`area-${idx}`"
            :d="seg.areaPath"
            :fill="`url(#${normalGradId})`"
          />

          <!-- Charging/recharge highlight bands -->
          <template v-for="jump in chargeJumps" :key="`band-${jump.key}`">
            <rect
              v-if="jump.isVertical"
              :x="jump.x2 - 7"
              :y="jump.y2"
              width="14"
              :height="Math.max(4, baseline - jump.y2)"
              rx="4"
              :fill="`url(#${chargeGradId})`"
            />
            <path
              v-else
              :d="jump.areaPath"
              :fill="`url(#${chargeGradId})`"
            />
          </template>

          <!-- Normal draining balance lines -->
          <path
            v-for="(seg, idx) in normalRuns"
            :key="`line-${idx}`"
            :d="seg.linePath"
            class="line line--normal"
          />

          <!-- Charging/recharge upward jump lines -->
          <line
            v-for="jump in chargeJumps"
            :key="`jump-${jump.key}`"
            :x1="jump.x1"
            :y1="jump.y1"
            :x2="jump.x2"
            :y2="jump.y2"
            class="line line--charge"
          />

          <!-- Hover crosshair -->
          <line
            v-if="activeTarget"
            :x1="activeTarget.x"
            :x2="activeTarget.x"
            :y1="pad.top"
            :y2="baseline"
            class="crosshair"
          />

          <!-- Recharge peak dots & +amount badges -->
          <template v-for="jump in chargeJumps" :key="`marker-${jump.key}`">
            <circle
              :cx="jump.x2"
              :cy="jump.y2"
              :r="activeTarget?.key === jump.key ? 5.5 : 4"
              class="dot dot--charge"
            />
            <text
              v-if="jump.showBadge"
              :x="jump.badgeX"
              :y="Math.max(13, jump.y2 - 8)"
              text-anchor="middle"
              class="recharge-badge"
            >
              +{{ formatAmount(jump.amount) }}
            </text>
          </template>

          <!-- Normal sample dots -->
          <template v-for="(point, index) in plotted" :key="point.key">
            <circle
              v-if="showNormalDot(point, index)"
              :cx="point.x"
              :cy="point.y"
              :r="
                activeTarget?.key === point.key
                  ? 5
                  : index === plotted.length - 1
                    ? 3.8
                    : 2.6
              "
              class="dot dot--normal"
              :class="{ 'dot--active': activeTarget?.key === point.key }"
            />
          </template>
        </g>

        <!-- X-axis time ticks -->
        <g class="x-axis">
          <text
            v-for="tick in xTicks"
            :key="tick.key"
            :x="tick.x"
            :y="height - 8"
            :text-anchor="tick.anchor"
            class="axis-text"
          >
            {{ tick.label }}
          </text>
        </g>
      </svg>

      <!-- Floating hover tooltip -->
      <div v-if="activeTarget" class="chart-tooltip" :style="tooltipStyle">
        <div class="chart-tooltip__date">{{ formatFullTime(activeTarget.t) }}</div>

        <template v-if="activeTarget.kind === 'historical'">
          <div class="chart-tooltip__row">
            <span class="tooltip-dot tooltip-dot--charge" />
            <span class="chart-tooltip__label">{{ rechargeLabel }}</span>
            <strong class="chart-tooltip__val chart-tooltip__val--charge">
              +{{ formatAmount(activeTarget.amount) }} {{ unit }}
            </strong>
          </div>
          <div class="chart-tooltip__sub">{{ noSnapshotNote }}</div>
        </template>

        <template v-else>
          <div class="chart-tooltip__row">
            <span
              class="tooltip-dot"
              :class="activeTarget.recharge > 0 ? 'tooltip-dot--charge' : 'tooltip-dot--normal'"
            />
            <span class="chart-tooltip__label">{{ balanceLabel }}</span>
            <strong class="chart-tooltip__val">
              {{ formatAmount(activeTarget.balance) }} {{ unit }}
            </strong>
          </div>
          <div v-if="activeTarget.recharge > 0" class="chart-tooltip__row">
            <span class="tooltip-dot tooltip-dot--charge" />
            <span class="chart-tooltip__label">{{ rechargeLabel }}</span>
            <strong class="chart-tooltip__val chart-tooltip__val--charge">
              +{{ formatAmount(activeTarget.recharge) }} {{ unit }}
            </strong>
          </div>
          <div
            v-if="
              activeTarget.recharge > 0 &&
              activeTarget.before !== undefined &&
              activeTarget.before !== null
            "
            class="chart-tooltip__sub"
          >
            {{ beforeLabel }} {{ formatAmount(activeTarget.before) }} {{ unit }}
          </div>
        </template>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";

let uidCounter = 0;

const props = defineProps({
  points: { type: Array, default: () => [] },
  historicalRecharges: { type: Array, default: () => [] },
  rangeStart: { type: Number, default: null },
  rangeEnd: { type: Number, default: null },
  height: { type: Number, default: 320 },
  emptyText: { type: String, default: "--" },
  balanceLabel: { type: String, default: "余额" },
  rechargeLabel: { type: String, default: "充值" },
  beforeLabel: { type: String, default: "充值前" },
  noSnapshotNote: { type: String, default: "暂无当时余额快照" },
  unit: { type: String, default: "元" },
});

uidCounter += 1;
const normalGradId = `balance-grad-normal-${uidCounter}`;
const chargeGradId = `balance-grad-charge-${uidCounter}`;
const clipId = `balance-clip-${uidCounter}`;

const container = ref(null);
const width = ref(0);
const activeTarget = ref(null);

const pad = { top: 28, right: 18, bottom: 28, left: 46 };

let observer = null;

function measure() {
  const element = container.value;
  if (!element) {
    return;
  }
  const next = element.clientWidth || element.getBoundingClientRect().width;
  if (next > 0) {
    width.value = Math.floor(next);
  }
}

onMounted(() => {
  measure();
  nextTick(measure);
  window.requestAnimationFrame?.(measure);
  window.addEventListener("resize", measure);
  if (container.value && typeof ResizeObserver !== "undefined") {
    observer = new ResizeObserver(measure);
    observer.observe(container.value);
  }
});

onBeforeUnmount(() => {
  observer?.disconnect();
  observer = null;
  window.removeEventListener("resize", measure);
});

function computeNiceMax(values) {
  const rawMax = Math.max(1, ...values);
  const padded = rawMax * 1.12;
  const magnitude = 10 ** Math.floor(Math.log10(padded));
  const step =
    [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((m) => padded / (magnitude * m) <= 1) ||
    10;
  return magnitude * step;
}

const niceMax = computed(() =>
  computeNiceMax(props.points.map((point) => Number(point.balance) || 0)),
);

const innerWidth = computed(() => Math.max(1, width.value - pad.left - pad.right));
const innerHeight = computed(() => Math.max(1, props.height - pad.top - pad.bottom));
const baseline = computed(() => pad.top + innerHeight.value);

const timeBounds = computed(() => {
  const allTimes = [
    ...props.points.map((p) => Number(p.t) || 0),
    ...props.historicalRecharges.map((r) => Number(r.t) || 0),
  ].filter((t) => t > 0);
  if (!allTimes.length) {
    return { minT: 0, maxT: 0, span: 0 };
  }
  const dataMin = Math.min(...allTimes);
  const dataMax = Math.max(...allTimes);
  const dataSpan = dataMax - dataMin;

  // Use the full requested window (7/30/90d) once recorded data spans > 36h
  // or when historical recharges appear earlier in the window; keep intraday
  // zoom when a brand-new install only has same-day snapshots.
  const hasWindow =
    typeof props.rangeStart === "number" &&
    typeof props.rangeEnd === "number" &&
    props.rangeEnd > props.rangeStart;
  if (hasWindow && (dataSpan >= 36 * 3600 || props.historicalRecharges.length > 0)) {
    const minT = Math.min(props.rangeStart, dataMin);
    const maxT = Math.max(props.rangeEnd, dataMax);
    return { minT, maxT, span: Math.max(0, maxT - minT) };
  }
  return { minT: dataMin, maxT: dataMax, span: Math.max(0, dataSpan) };
});

const xAt = (t) => {
  const { minT, span } = timeBounds.value;
  if (span <= 0) {
    return pad.left + innerWidth.value / 2;
  }
  return pad.left + innerWidth.value * ((t - minT) / span);
};

const yAt = (balance) =>
  pad.top + innerHeight.value * (1 - Math.max(0, Number(balance) || 0) / niceMax.value);

const plotted = computed(() =>
  props.points.map((point, index) => {
    const t = Number(point.t) || 0;
    const balance = Number(point.balance) || 0;
    const recharge = Number(point.recharge) || 0;
    return {
      ...point,
      kind: "balance",
      t,
      balance,
      recharge,
      key: `b-${t}-${index}`,
      x: xAt(t),
      y: yAt(balance),
    };
  }),
);

const plottedHistorical = computed(() => {
  let lastBadgeX = -Infinity;
  return props.historicalRecharges.map((item, index) => {
    const t = Number(item.t) || 0;
    const amount = Number(item.amount) || 0;
    const x = xAt(t);
    const badgeX = Math.max(
      pad.left + 22,
      Math.min(width.value - pad.right - 22, x),
    );
    const showBadge = badgeX - lastBadgeX >= 52;
    if (showBadge) {
      lastBadgeX = badgeX;
    }
    return {
      kind: "historical",
      key: `h-${t}-${index}`,
      t,
      amount,
      x,
      y: baseline.value - 24,
      badgeX,
      showBadge,
    };
  });
});

// Split the battery curve into normal draining runs and green recharge jumps.
const segmented = computed(() => {
  const pts = plotted.value;
  const runs = [];
  const jumps = [];
  if (pts.length < 2) {
    return { runs, jumps };
  }

  let currentRun = [pts[0]];
  let lastBadgeX = -Infinity;

  const flushRun = () => {
    if (currentRun.length < 2) {
      return;
    }
    const linePath = currentRun
      .map((pt, idx) => `${idx === 0 ? "M" : "L"}${pt.x.toFixed(1)},${pt.y.toFixed(1)}`)
      .join(" ");
    const first = currentRun[0];
    const last = currentRun[currentRun.length - 1];
    const areaPath = `${linePath} L${last.x.toFixed(1)},${baseline.value.toFixed(1)} L${first.x.toFixed(1)},${baseline.value.toFixed(1)} Z`;
    runs.push({ linePath, areaPath });
  };

  for (let index = 1; index < pts.length; index += 1) {
    const prev = pts[index - 1];
    const curr = pts[index];
    const isCharge = curr.recharge > 0 || curr.balance > prev.balance + 0.0001;
    if (isCharge) {
      flushRun();
      const amount = curr.recharge > 0 ? curr.recharge : curr.balance - prev.balance;
      const isVertical = Math.abs(curr.x - prev.x) < 1.5;
      const badgeX = Math.max(
        pad.left + 22,
        Math.min(width.value - pad.right - 22, curr.x),
      );
      const showBadge = badgeX - lastBadgeX >= 52;
      if (showBadge) {
        lastBadgeX = badgeX;
      }
      const areaPath = `M${prev.x.toFixed(1)},${prev.y.toFixed(1)} L${curr.x.toFixed(1)},${curr.y.toFixed(1)} L${curr.x.toFixed(1)},${baseline.value.toFixed(1)} L${prev.x.toFixed(1)},${baseline.value.toFixed(1)} Z`;
      jumps.push({
        key: curr.key,
        index,
        x1: prev.x,
        y1: prev.y,
        x2: curr.x,
        y2: curr.y,
        amount,
        isVertical,
        areaPath,
        badgeX,
        showBadge,
      });
      currentRun = [curr];
    } else {
      currentRun.push(curr);
    }
  }
  flushRun();

  return { runs, jumps };
});

const normalRuns = computed(() => segmented.value.runs);
const chargeJumps = computed(() => segmented.value.jumps);

const gridLines = computed(() => {
  const segments = 4;
  return Array.from({ length: segments + 1 }, (_, index) => {
    const ratio = (segments - index) / segments;
    const raw = niceMax.value * ratio;
    const label = raw >= 10 || raw === Math.round(raw) ? Math.round(raw) : raw.toFixed(1);
    return {
      label,
      y: pad.top + (innerHeight.value / segments) * index,
    };
  });
});

const xTicks = computed(() => {
  const { minT, maxT, span } = timeBounds.value;
  if (!plotted.value.length && !plottedHistorical.value.length) {
    return [];
  }
  if (span <= 0) {
    return [
      {
        key: "single",
        x: pad.left + innerWidth.value / 2,
        label: formatTickTime(minT, 0, false),
        anchor: "middle",
      },
    ];
  }

  const maxTicks = Math.max(2, Math.min(6, Math.floor(innerWidth.value / 110)));
  const startDate = new Date(minT * 1000).toDateString();
  const endDate = new Date(maxT * 1000).toDateString();
  const crossesDay = startDate !== endDate;

  return Array.from({ length: maxTicks }, (_, index) => {
    const ratio = maxTicks === 1 ? 0 : index / (maxTicks - 1);
    const t = minT + span * ratio;
    const x = pad.left + innerWidth.value * ratio;
    const anchor = index === 0 ? "start" : index === maxTicks - 1 ? "end" : "middle";
    return {
      key: `tick-${index}`,
      x,
      label: formatTickTime(t, span, crossesDay),
      anchor,
    };
  });
});

const showNormalDot = (point, index) => {
  if (point.recharge > 0) {
    return false;
  }
  if (activeTarget.value?.key === point.key || index === plotted.value.length - 1) {
    return true;
  }
  return plotted.value.length <= 24;
};

const hoverCandidates = computed(() => [
  ...plottedHistorical.value,
  ...plotted.value,
]);

const tooltipStyle = computed(() => {
  if (!activeTarget.value) {
    return {};
  }
  const flipLeft = activeTarget.value.x > width.value * 0.62;
  const left = flipLeft
    ? Math.max(8, activeTarget.value.x - 184)
    : Math.min(Math.max(8, width.value - 188), activeTarget.value.x + 14);
  const top = Math.max(8, Math.min(props.height - 104, activeTarget.value.y - 26));
  return {
    left: `${left}px`,
    top: `${top}px`,
  };
});

function onPointerMove(event) {
  if (!hoverCandidates.value.length) {
    return;
  }
  const rect = event.currentTarget.getBoundingClientRect();
  const localX = event.clientX - rect.left;
  let nearest = null;
  let bestDist = Infinity;
  for (const pt of hoverCandidates.value) {
    const dist = Math.abs(pt.x - localX);
    if (
      dist < bestDist ||
      (Math.abs(dist - bestDist) < 0.5 && (pt.recharge > 0 || pt.kind === "historical"))
    ) {
      bestDist = dist;
      nearest = pt;
    }
  }
  activeTarget.value = nearest;
}

function formatTickTime(epochSeconds, spanSeconds, crossesDay) {
  const date = new Date(epochSeconds * 1000);
  if (Number.isNaN(date.getTime())) {
    return "--";
  }
  const pad2 = (n) => String(n).padStart(2, "0");
  const md = `${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
  const hm = `${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
  if (spanSeconds >= 36 * 3600) {
    return md;
  }
  return crossesDay ? `${md} ${hm}` : hm;
}

function formatFullTime(epochSeconds) {
  const date = new Date(epochSeconds * 1000);
  if (Number.isNaN(date.getTime())) {
    return "--";
  }
  const pad2 = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())} ${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
}

function formatAmount(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return "--";
  }
  if (number === Math.round(number)) {
    return String(number);
  }
  return number.toFixed(2);
}
</script>

<style scoped>
.line-chart {
  position: relative;
  width: 100%;
  min-height: 180px;
}

.line-chart__svg {
  display: block;
  overflow: visible;
  touch-action: pan-y;
}

.grid-line {
  stroke: var(--stats-border);
  stroke-width: 1;
}

.axis-text {
  fill: var(--stats-subtle);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.line {
  fill: none;
  stroke-linejoin: round;
  stroke-linecap: round;
}

.line--normal {
  stroke: rgb(var(--v-theme-primary));
  stroke-width: 2.4;
}

.line--charge {
  stroke: rgb(var(--v-theme-success));
  stroke-width: 2.8;
}

.historical-line {
  stroke: rgba(var(--v-theme-success), 0.45);
  stroke-width: 1.5;
  stroke-dasharray: 4 3;
  transition: stroke 0.15s ease;
}

.historical-line--active {
  stroke: rgb(var(--v-theme-success));
  stroke-width: 2;
}

.crosshair {
  stroke: var(--stats-border-strong);
  stroke-width: 1;
  stroke-dasharray: 4 3;
}

.dot {
  stroke: var(--stats-card);
  stroke-width: 1.6;
  transition: r 0.12s ease;
}

.dot--normal {
  fill: rgb(var(--v-theme-primary));
}

.dot--charge {
  fill: rgb(var(--v-theme-success));
  stroke-width: 2;
}

.dot--active {
  stroke-width: 2.2;
}

.recharge-badge {
  fill: rgb(var(--v-theme-success));
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.recharge-badge--muted {
  fill: rgba(var(--v-theme-success), 0.85);
}

.chart-tooltip {
  position: absolute;
  pointer-events: none;
  min-width: 168px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--stats-surface);
  border: 1px solid var(--stats-border);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
  font-size: 12px;
  z-index: 5;
}

.chart-tooltip__date {
  font-weight: 600;
  color: var(--stats-text);
  margin-bottom: 6px;
  font-variant-numeric: tabular-nums;
}

.chart-tooltip__row {
  display: flex;
  align-items: center;
  gap: 6px;
  line-height: 1.65;
}

.chart-tooltip__label {
  color: var(--stats-muted);
  flex: 1 1 auto;
}

.chart-tooltip__val {
  color: var(--stats-text);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.chart-tooltip__val--charge {
  color: rgb(var(--v-theme-success));
}

.chart-tooltip__sub {
  margin-top: 2px;
  padding-left: 14px;
  color: var(--stats-subtle);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.tooltip-dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  flex: 0 0 auto;
}

.tooltip-dot--normal {
  background: rgb(var(--v-theme-primary));
}

.tooltip-dot--charge {
  background: rgb(var(--v-theme-success));
}

.empty-line {
  padding: 72px 0;
  text-align: center;
  font-size: 14px;
  color: var(--stats-muted);
}
</style>
