<template>
  <div>
    <div v-if="balances.length" class="overview-grid">
      <StatCard
        v-for="balance in balances"
        :key="balance.key"
        :label="balance.label"
        :value="formatMoney(balance.money)"
        :unit="t('common.yuan', '元')"
        :meta="balanceMeta(balance)"
        :icon="feeIcon(balance.key)"
        clickable
        :active="selectedFee === balance.key"
        @select="selectedFee = balance.key"
      />
    </div>

    <UsageView
      v-model:fee="selectedFee"
      :refresh-key="refreshKey"
    />

    <div class="panel-grid panel-grid--equal">
      <section class="stat-card panel-card">
        <div class="card-head compact">
          <div class="section-title">{{ t("overview.account", "账户信息") }}</div>
        </div>
        <div class="meta-list">
          <div v-for="row in accountRows" :key="row.label" class="meta-row">
            <span class="meta-row__label">{{ row.label }}</span>
            <strong class="meta-row__value">{{ row.value }}</strong>
          </div>
        </div>
      </section>

      <section class="stat-card panel-card">
        <div class="card-head compact">
          <div class="section-title">{{ t("overview.config", "检测配置") }}</div>
        </div>
        <div class="meta-list">
          <div v-for="row in configRows" :key="row.key" class="meta-row">
            <span class="meta-row__label">{{ row.label }}</span>
            <span
              v-if="row.isBool"
              class="bool-badge"
              :class="row.raw ? 'bool-badge--on' : 'bool-badge--off'"
            >
              {{ row.value }}
            </span>
            <strong v-else class="meta-row__value">{{ row.value }}</strong>
          </div>
        </div>
      </section>
    </div>

    <section
      v-if="!balances.length && !state?.error"
      class="stat-card panel-card"
    >
      <div class="empty-state centered">
        {{ t("overview.empty", "暂无余额数据，请先在插件配置中填写 openid。") }}
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, ref } from "vue";
import { t } from "../i18n";
import StatCard from "../components/StatCard.vue";
import UsageView from "./UsageView.vue";

const props = defineProps({
  state: { type: Object, default: null },
  refreshKey: { type: Number, default: 0 },
});

const selectedFee = ref("light");

const balances = computed(() => props.state?.balances || []);

const accountRows = computed(() => {
  const account = props.state?.account || {};
  return [
    { label: t("overview.name", "姓名"), value: account.name || "--" },
    { label: t("overview.school", "学校"), value: account.school || "--" },
    { label: t("overview.building", "楼栋"), value: account.building || "--" },
    { label: t("overview.room", "房间"), value: account.room || "--" },
  ];
});

const configRows = computed(() => {
  const config = props.state?.config || {};
  const entries = [
    {
      key: "auto_check",
      label: t("overview.autoCheckLabel", "自动检测"),
      raw: config.auto_check,
    },
    {
      key: "interval_minutes",
      label: t("overview.intervalLabel", "检测频率"),
      raw: config.interval_minutes,
    },
    {
      key: "llm_tool",
      label: t("overview.llmToolLabel", "LLM 工具"),
      raw: config.llm_tool,
    },
    {
      key: "reminders",
      label: t("overview.remindersLabel", "提醒规则"),
      raw: config.reminders,
    },
    {
      key: "openid_configured",
      label: t("overview.openidLabel", "OpenID"),
      raw: config.openid_configured,
    },
  ];
  return entries.map((entry) => {
    const isBool = typeof entry.raw === "boolean";
    let value = "--";
    if (isBool) {
      value = entry.raw
        ? t("common.enabled", "已启用")
        : t("common.disabled", "已停用");
    } else if (entry.raw !== undefined && entry.raw !== null) {
      value =
        entry.key === "interval_minutes"
          ? `${entry.raw} ${t("common.minutes", "分钟")}`
          : String(entry.raw);
    }
    return { ...entry, isBool, value };
  });
});

function balanceMeta(balance) {
  const parts = [];
  if (balance.quantity !== null && balance.quantity !== undefined) {
    parts.push(`${formatMoney(balance.quantity)} ${balance.unit}`);
  }
  if (balance.time) {
    parts.push(balance.time);
  }
  return parts.join(" · ");
}

function feeIcon(key) {
  if (key === "light") {
    return "$flash";
  }
  if (key === "ac") {
    return "$ac";
  }
  if (key === "water") {
    return "$water";
  }
  return "$fire";
}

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
.bool-badge {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}

.bool-badge--on {
  background: var(--stats-success-soft);
  color: rgb(var(--v-theme-success));
}

.bool-badge--off {
  background: rgba(var(--v-theme-on-surface), 0.08);
  color: var(--stats-subtle);
}
</style>
