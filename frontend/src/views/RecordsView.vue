<template>
  <div>
    <div class="section-toolbar">
      <div>
        <h2 class="section-title">{{ t("records.title", "充值记录") }}</h2>
        <div class="section-subtitle">{{ recordsCaption }}</div>
      </div>
      <div class="range-switch" role="group">
        <button
          v-for="option in kindOptions"
          :key="option.value"
          type="button"
          class="range-chip"
          :class="{ active: kind === option.value }"
          @click="selectKind(option.value)"
        >
          {{ option.title }}
        </button>
      </div>
    </div>

    <section class="stat-card panel-card">
      <div class="card-head compact">
        <div>
          <div class="section-title">{{ recordsCaption }}</div>
          <div class="section-subtitle">{{ totalCaption }}</div>
        </div>
        <div class="section-metric">
          <span class="metric-label">{{ t("records.totalAmountLabel", "合计金额") }}</span>
          <span class="metric-value" :class="{ 'amount-positive': kind !== 'consume' }">
            {{ formatMoney(totalAmount) }} {{ t("common.yuan", "元") }}
          </span>
        </div>
      </div>

      <div v-if="loading && !items.length" class="loading-wrap">
        <v-progress-circular indeterminate color="grey-darken-1" />
      </div>

      <div v-else class="table-wrap">
        <table class="records-table">
          <thead>
            <tr>
              <th class="text-left">{{ t("records.time", "时间") }}</th>
              <th class="text-right">{{ t("records.amount", "金额（元）") }}</th>
              <th class="text-left">{{ t("records.desc", "说明") }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(record, index) in pageItems" :key="`${record.time}-${index}`">
              <td class="text-left mono time-cell">{{ record.time || "--" }}</td>
              <td
                class="text-right mono amount-cell"
                :class="{ 'amount-positive': kind !== 'consume' && Number(record.amount) > 0 }"
              >
                {{
                  kind !== "consume" && Number(record.amount) > 0
                    ? `+${formatMoney(record.amount)}`
                    : formatMoney(record.amount)
                }}
              </td>
              <td class="text-left desc-cell">{{ record.desc || "--" }}</td>
            </tr>
            <tr v-if="!pageItems.length">
              <td colspan="3" class="empty-cell">
                {{ emptyText }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="pageCount > 1" class="records-footer">
        <span class="footer-caption">{{ totalCaption }}</span>
        <v-pagination
          v-model="page"
          :length="pageCount"
          :total-visible="5"
          density="compact"
          size="small"
          rounded="circle"
        />
      </div>
    </section>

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

const props = defineProps({
  refreshKey: { type: Number, default: 0 },
});

const PAGE_SIZE = 20;

const kindOptions = computed(() => [
  { title: t("records.kindLight", "照明充值"), value: "light" },
  { title: t("records.kindAc", "空调充值"), value: "ac" },
  { title: t("records.kindWater", "水费充值"), value: "water" },
  { title: t("records.kindConsume", "用水明细"), value: "consume" },
]);

const kind = ref("light");
const items = ref([]);
const loading = ref(false);
const loadError = ref("");
const page = ref(1);

const pageItems = computed(() => {
  const start = (page.value - 1) * PAGE_SIZE;
  return items.value.slice(start, start + PAGE_SIZE);
});

const pageCount = computed(() =>
  Math.max(1, Math.ceil(items.value.length / PAGE_SIZE)),
);

const totalAmount = computed(() =>
  items.value.reduce((sum, item) => sum + Number(item.amount || 0), 0),
);

const recordsCaption = computed(() => {
  const current = kindOptions.value.find((item) => item.value === kind.value);
  return current?.title || "";
});

const totalCaption = computed(() =>
  t("records.total", "共 {count} 条 · 合计 {amount} 元", {
    count: items.value.length,
    amount: formatMoney(totalAmount.value),
  }),
);

const emptyText = computed(() =>
  loading.value
    ? t("records.loading", "加载中...")
    : t("records.empty", "暂无记录"),
);

function selectKind(nextKind) {
  if (kind.value === nextKind) {
    return;
  }
  kind.value = nextKind;
  load();
}

async function load() {
  loading.value = true;
  loadError.value = "";
  page.value = 1;
  try {
    const result = await apiGet("page/records", { type: kind.value });
    items.value = result?.items || [];
    if (result?.error) {
      loadError.value = result.error;
    }
  } catch (error) {
    loadError.value = error?.message || t("error.generic", "操作失败");
    items.value = [];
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
</script>

<style scoped>
.table-wrap {
  width: 100%;
  overflow-x: auto;
}

.records-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}

.records-table th {
  padding: 10px 12px;
  color: var(--stats-subtle);
  font-size: 12px;
  font-weight: 600;
  border-bottom: 1px solid var(--stats-border);
  white-space: nowrap;
}

.records-table td {
  padding: 12px;
  border-bottom: 1px solid var(--stats-border);
  color: var(--stats-text);
}

.records-table tbody tr:last-child td {
  border-bottom: 0;
}

.records-table tbody tr:hover td {
  background: rgba(var(--v-theme-on-surface), 0.03);
}

.time-cell {
  color: var(--stats-muted);
  white-space: nowrap;
}

.amount-cell {
  font-weight: 600;
  white-space: nowrap;
}

.amount-positive {
  color: rgb(var(--v-theme-success)) !important;
}

.desc-cell {
  color: var(--stats-text);
}

.empty-cell {
  padding: 40px 0 !important;
  text-align: center;
  color: var(--stats-muted) !important;
  font-size: 14px;
}

.records-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--stats-border);
}

.footer-caption {
  color: var(--stats-subtle);
  font-size: 12px;
}
</style>
