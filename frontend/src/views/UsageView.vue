<template>
  <div>
    <div class="section-toolbar">
      <div>
        <h2 class="section-title">{{ t("usage.title", "水电余额曲线") }}</h2>
        <div class="section-subtitle">
          {{ t("usage.caption", "消费时蓝色下降，充值时绿色跃升（充值记录同步自学校接口）") }}
        </div>
      </div>
      <div class="usage-controls">
        <div class="range-switch" role="group">
          <button
            v-for="option in feeOptions"
            :key="option.value"
            type="button"
            class="range-chip"
            :class="{ active: fee === option.value }"
            @click="selectFee(option.value)"
          >
            {{ option.title }}
          </button>
        </div>
        <div class="range-switch" role="group">
          <button
            v-for="option in dayOptions"
            :key="option.value"
            type="button"
            class="range-chip"
            :class="{ active: days === option.value }"
            @click="selectDays(option.value)"
          >
            {{ option.title }}
          </button>
        </div>
      </div>
    </div>

    <div class="panel-grid">
      <section class="stat-card panel-card chart-panel">
        <div class="card-head">
          <div>
            <div class="section-title">
              {{ t("usage.chartTitle", "余额走势") }}（{{ currentLabel }}）
            </div>
            <div class="section-subtitle">{{ rangeCaption }}</div>
          </div>
          <div class="chart-legend">
            <span class="legend-item">
              <span class="legend-dot legend-dot--usage" />
              <span>{{ t("usage.legendBalance", "余额走势") }}</span>
            </span>
            <span class="legend-item">
              <span class="legend-dot legend-dot--recharge" />
              <span>{{ t("usage.legendRechargeJump", "充值跃升") }}</span>
            </span>
          </div>
        </div>

        <div v-if="loading && !balancePoints.length && !historicalRecharges.length" class="loading-wrap">
          <v-progress-circular indeterminate color="grey-darken-1" />
        </div>
        <TrendLineChart
          v-else
          :points="balancePoints"
          :historical-recharges="historicalRecharges"
          :range-start="usage.range_start"
          :range-end="usage.range_end"
          :height="320"
          :balance-label="t('usage.balanceLabel', '余额')"
          :recharge-label="t('usage.legendRecharge', '充值')"
          :before-label="t('usage.beforeRecharge', '充值前')"
          :no-snapshot-note="t('usage.noSnapshotNote', '暂无当时余额快照')"
          :unit="t('common.yuan', '元')"
          :empty-text="t('usage.noData', '暂无余额数据，插件查询到余额后会自动记录')"
        />
      </section>

      <div class="usage-side-column">
        <section class="stat-card panel-card summary-card">
          <div class="card-label">
            {{
              t("usage.summaryTitle", "{range}总用量（{fee}）", {
                range: currentRangeLabel,
                fee: currentLabel,
              })
            }}
          </div>
          <div class="summary-hero">
            <span>{{ formatMoney(usage.total) }}</span>
            <span class="summary-hero__unit">{{ t("common.yuan", "元") }}</span>
          </div>
          <div v-if="sampleMeta" class="card-note">{{ sampleMeta }}</div>

          <div class="summary-meta-list">
            <div class="summary-meta-item">
              <span>{{ t("usage.maxDayLabel", "单日最高") }}</span>
              <strong>{{ formatMoney(usage.max_day) }} {{ t("common.yuan", "元") }}</strong>
            </div>
            <div class="summary-meta-item">
              <span>{{ t("usage.avgDayLabel", "日均用量") }}</span>
              <strong>{{ avgDayLabel }}</strong>
            </div>
            <div class="summary-meta-item">
              <span>{{ t("usage.activeDaysLabel", "有记录天数") }}</span>
              <strong>{{ usage.active_days ?? 0 }}</strong>
            </div>
            <div class="summary-meta-item">
              <span>{{ t("usage.rechargeLabel", "区间充值") }}</span>
              <strong :class="{ 'recharge-text': rechargeTotal > 0 }">
                {{ rechargeTotal > 0 ? `+${formatMoney(rechargeTotal)}` : formatMoney(0) }}
                {{ t("common.yuan", "元") }}
              </strong>
            </div>
          </div>
        </section>

        <section class="stat-card panel-card">
          <div class="card-head compact">
            <div class="section-title">{{ t("usage.rechargeListTitle", "区间充值明细") }}</div>
            <span v-if="rechargeEvents.length" class="recharge-count-pill">
              {{
                t("usage.rechargeCount", "{count} 笔", {
                  count: rechargeEvents.length,
                })
              }}
            </span>
          </div>

          <div v-if="rechargeEvents.length" class="meta-list recharge-list--scrollable">
            <div
              v-for="item in rechargeEvents"
              :key="item.date"
              class="meta-row"
            >
              <span class="meta-row__label mono">{{ item.date }}</span>
              <strong class="meta-row__value mono recharge-text">
                +{{ formatMoney(item.value) }} {{ t("common.yuan", "元") }}
              </strong>
            </div>
          </div>
          <div v-else class="empty-state">
            {{ t("usage.noRecharges", "当前时间范围内暂无充值记录") }}
          </div>
        </section>
      </div>
    </div>

    <v-alert
      v-if="loadError"
      type="warning"
      variant="tonal"
      density="comfortable"
      rounded="lg"
      class="mt-4"
      :text="loadError"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { apiGet } from "../api";
import { t } from "../i18n";
import TrendLineChart from "../components/TrendLineChart.vue";

const props = defineProps({
  refreshKey: { type: Number, default: 0 },
  fee: { type: String, default: "light" },
});

const emit = defineEmits(["update:fee"]);

const feeOptions = computed(() => [
  { title: t("fee.light", "照明"), value: "light" },
  { title: t("fee.ac", "空调"), value: "ac" },
  { title: t("fee.water", "水表"), value: "water" },
  { title: t("fee.hot_water", "热水"), value: "hot_water" },
]);

const dayOptions = computed(() => [
  { title: t("range.days7", "近 7 天"), value: 7 },
  { title: t("range.days30", "近 30 天"), value: 30 },
  { title: t("range.days90", "近 90 天"), value: 90 },
]);

const fee = ref(props.fee || "light");
const days = ref(30);
const usage = ref({});
const loading = ref(false);
const loadError = ref("");

const currentLabel = computed(
  () => feeOptions.value.find((item) => item.value === fee.value)?.title || fee.value,
);

const currentRangeLabel = computed(
  () => dayOptions.value.find((item) => item.value === days.value)?.title || `${days.value} 天`,
);

const rechargeEvents = computed(() =>
  [...(usage.value.recharges || [])]
    .filter((item) => Number(item?.value) > 0)
    .reverse(),
);

const rechargeTotal = computed(() => {
  if (typeof usage.value.recharge_total === "number") {
    return usage.value.recharge_total;
  }
  return rechargeEvents.value.reduce((sum, item) => sum + Number(item.value || 0), 0);
});

const balancePoints = computed(() =>
  (usage.value.balance_series || []).map((point) => ({
    t: Number(point.t) || 0,
    balance: Number(point.balance) || 0,
    recharge: Number(point.recharge) || 0,
    before: point.before,
  })),
);

const historicalRecharges = computed(() =>
  (usage.value.historical_recharges || []).map((item) => ({
    t: Number(item.t) || 0,
    date: item.date,
    amount: Number(item.amount) || 0,
  })),
);

const rangeCaption = computed(() => {
  const parts = [
    t("usage.rangeCaption", "{days} 天 · {points} 个采样点", {
      days: days.value,
      points: balancePoints.value.length,
    }),
  ];
  if (rechargeEvents.value.length > 0) {
    parts.push(
      t("usage.rechargeSummary", "{count} 笔充值", {
        count: rechargeEvents.value.length,
      }),
    );
  }
  return parts.join(" · ");
});

const sampleMeta = computed(() => {
  if (!usage.value.first_at) {
    return "";
  }
  return t("usage.firstSample", "最早样本 {date}", {
    date: formatDate(usage.value.first_at * 1000),
  });
});

const avgDayLabel = computed(() => {
  const active = Number(usage.value.active_days || 0);
  const total = Number(usage.value.total || 0);
  if (!active || !Number.isFinite(total)) {
    return "--";
  }
  return `${formatMoney(total / active)} ${t("common.yuan", "元")}`;
});

function selectFee(nextFee) {
  if (fee.value === nextFee) {
    return;
  }
  fee.value = nextFee;
  emit("update:fee", nextFee);
  load();
}

function selectDays(nextDays) {
  if (days.value === nextDays) {
    return;
  }
  days.value = nextDays;
  load();
}

watch(
  () => props.fee,
  (nextFee) => {
    if (nextFee && nextFee !== fee.value) {
      fee.value = nextFee;
      load();
    }
  },
);

async function load() {
  loading.value = true;
  loadError.value = "";
  try {
    usage.value = await apiGet("page/usage", { days: days.value, fee: fee.value });
  } catch (error) {
    loadError.value = error?.message || t("error.generic", "操作失败");
    usage.value = {};
  } finally {
    loading.value = false;
  }
}

watch(
  () => props.refreshKey,
  () => load(),
);

onMounted(load);

function formatMoney(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return "--";
  }
  if (number === Math.round(number)) {
    return String(number);
  }
  return number.toFixed(2);
}

function formatDate(timestamp) {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) {
    return "--";
  }
  const pad = (part) => String(part).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}
</script>

<style scoped>
.usage-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.chart-panel {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.chart-legend {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 500;
  color: var(--stats-muted);
}

.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 3px;
  display: inline-block;
}

.legend-dot--usage {
  background: rgb(var(--v-theme-primary));
  border-radius: 999px;
}

.legend-dot--recharge {
  background: rgba(var(--v-theme-success), 0.35);
  border: 1.5px solid rgb(var(--v-theme-success));
}

.usage-side-column {
  display: grid;
  grid-template-rows: auto 1fr;
  gap: 20px;
  min-width: 0;
  width: 100%;
}

.summary-card {
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.summary-hero {
  margin-top: 10px;
  display: flex;
  align-items: baseline;
  gap: 6px;
  font-size: clamp(32px, 3vw, 42px);
  line-height: 1.04;
  font-weight: 700;
  letter-spacing: -0.03em;
}

.summary-hero__unit {
  font-size: 17px;
  font-weight: 600;
  color: var(--stats-subtle);
  letter-spacing: 0;
}

.summary-meta-list {
  margin-top: 18px;
  border-top: 1px solid var(--stats-border);
  padding-top: 14px;
  display: grid;
  gap: 10px;
}

.summary-meta-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  color: var(--stats-muted);
  font-size: 14px;
}

.summary-meta-item strong {
  color: var(--stats-text);
  font-weight: 600;
}

.recharge-text {
  color: rgb(var(--v-theme-success)) !important;
}

.recharge-count-pill {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  background: var(--stats-success-soft);
  color: rgb(var(--v-theme-success));
  font-size: 12px;
  font-weight: 600;
}

.recharge-list--scrollable {
  max-height: 230px;
  overflow-y: auto;
  padding-right: 4px;
}
</style>
