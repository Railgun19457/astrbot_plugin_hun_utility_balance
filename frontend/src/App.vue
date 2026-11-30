<template>
  <v-app :theme="themeName">
    <v-main class="stats-page" :class="{ 'is-dark': isDark }">
      <div class="stats-shell">
        <header class="page-topbar">
          <div class="page-topbar__left">
            <nav class="plugin-tabs" role="tablist">
              <button
                v-for="item in navTabs"
                :key="item.value"
                type="button"
                role="tab"
                class="plugin-tab"
                :class="{ 'plugin-tab--active': tab === item.value }"
                :aria-selected="tab === item.value"
                @click="tab = item.value"
              >
                <v-icon :icon="item.icon" size="16" />
                <span>{{ item.label }}</span>
              </button>
            </nav>
          </div>

          <div class="page-topbar__right">
            <span v-if="accountLine" class="status-pill status-pill--muted">
              {{ accountLine }}
            </span>
            <span v-if="state?.config?.auto_check" class="status-pill status-pill--primary">
              <v-icon icon="$history" size="14" />
              {{
                t("header.autoCheck", "自动检测每 {minutes} 分钟", {
                  minutes: state?.config?.interval_minutes ?? "--",
                })
              }}
            </span>
            <span v-if="state?.history?.snapshots > 0" class="status-pill">
              {{
                t("header.snapshots", "已记录 {count} 条余额", {
                  count: state?.history?.snapshots ?? 0,
                })
              }}
            </span>
            <button
              type="button"
              class="action-btn"
              :disabled="refreshing"
              @click="refreshAll"
            >
              <v-icon
                icon="$refresh"
                size="16"
                :class="{ 'spin-icon': refreshing }"
              />
              <span>{{ t("refresh", "刷新") }}</span>
            </button>
          </div>
        </header>

        <v-alert
          v-if="loadError"
          type="error"
          variant="tonal"
          density="comfortable"
          rounded="lg"
          class="mb-4"
          :text="loadError"
        />

        <div v-if="initialLoading && !state" class="loading-wrap">
          <v-progress-circular indeterminate color="grey-darken-1" />
        </div>

        <template v-else>
          <OverviewView
            v-if="tab === 'overview'"
            :state="state"
            :refresh-key="refreshKey"
          />
          <RecordsView v-else :refresh-key="refreshKey" />
        </template>
      </div>
    </v-main>

    <v-snackbar v-model="snackbar.show" :color="snackbar.color" timeout="2600">
      {{ snackbar.text }}
    </v-snackbar>
  </v-app>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import { waitForBridge } from "./bridge";
import { apiGet, apiPost } from "./api";
import { isDark, syncContext, t } from "./i18n";
import { THEME_DARK, THEME_LIGHT } from "./theme";
import OverviewView from "./views/OverviewView.vue";
import RecordsView from "./views/RecordsView.vue";

const tab = ref("overview");
const state = ref(null);
const initialLoading = ref(true);
const loadError = ref("");
const refreshing = ref(false);
const refreshKey = ref(0);
const snackbar = reactive({ show: false, text: "", color: "success" });

const themeName = computed(() => (isDark.value ? THEME_DARK : THEME_LIGHT));

const navTabs = computed(() => [
  { value: "overview", label: t("nav.overview", "总览"), icon: "$dashboard" },
  { value: "records", label: t("nav.records", "充值记录"), icon: "$card" },
]);

const accountLine = computed(() => {
  const account = state.value?.account;
  if (!account) {
    return "";
  }
  const building = String(account.building || "").trim();
  const room = String(account.room || "").trim();
  if (building && room && room.startsWith(building)) {
    return room;
  }
  return [building, room].filter(Boolean).join(" ");
});

function notify(text, color = "success") {
  snackbar.text = text;
  snackbar.color = color;
  snackbar.show = true;
}

async function loadState() {
  loadError.value = "";
  try {
    state.value = await apiGet("page/state");
  } catch (error) {
    loadError.value = error?.message || t("error.generic", "操作失败");
  } finally {
    initialLoading.value = false;
  }
}

async function refreshAll() {
  refreshing.value = true;
  try {
    await apiPost("page/refresh");
    await loadState();
    refreshKey.value += 1;
    notify(t("header.refreshed", "已刷新最新余额"));
  } catch (error) {
    notify(error?.message || t("error.generic", "操作失败"), "error");
  } finally {
    refreshing.value = false;
  }
}

watch(
  () => state.value?.error,
  (error) => {
    loadError.value = error || "";
  },
);

onMounted(async () => {
  const bridge = await waitForBridge();
  syncContext(bridge.getContext?.());
  if (typeof bridge.onContext === "function") {
    bridge.onContext(syncContext);
  }
  await loadState();
});
</script>

<style>
:root {
  --astrbot-radius-control: 12px;
  --astrbot-radius-card: 16px;
  --astrbot-radius-pill: 999px;
}

html,
body {
  margin: 0;
  padding: 0;
  background: rgb(var(--v-theme-background));
  color: rgb(var(--v-theme-on-surface));
  font-family:
    "SF Pro Display", "SF Pro Text", -apple-system, BlinkMacSystemFont,
    "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC",
    "Microsoft YaHei", sans-serif;
  -webkit-font-smoothing: antialiased;
}

.v-application {
  background: rgb(var(--v-theme-background));
}

/* Three-tier light elevation (#f2f2f7 chrome -> #f8f9fb canvas -> #ffffff cards) */
.stats-page {
  --stats-bg: rgb(var(--v-theme-background));
  --stats-surface: rgb(var(--v-theme-surface));
  --stats-card: #ffffff;
  --stats-card-border: rgba(15, 23, 42, 0.06);
  --stats-card-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
  --stats-text: rgb(var(--v-theme-on-surface));
  --stats-muted: rgba(var(--v-theme-on-surface), 0.68);
  --stats-subtle: rgba(var(--v-theme-on-surface), 0.56);
  --stats-border: rgba(var(--v-theme-on-surface), 0.08);
  --stats-border-strong: rgba(var(--v-theme-on-surface), 0.14);
  --stats-soft: rgba(var(--v-theme-primary), 0.1);
  --stats-soft-strong: rgba(var(--v-theme-primary), 0.16);
  --stats-success-soft: rgba(var(--v-theme-success), 0.12);
  min-height: 100vh;
  background: var(--stats-bg);
}

.stats-page.is-dark {
  --stats-card: rgba(var(--v-theme-on-surface), 0.06);
  --stats-card-border: transparent;
  --stats-card-shadow: none;
  --stats-border: rgba(var(--v-theme-on-surface), 0.14);
  --stats-border-strong: rgba(var(--v-theme-on-surface), 0.18);
  --stats-soft: rgba(var(--v-theme-primary), 0.12);
  --stats-soft-strong: rgba(var(--v-theme-primary), 0.2);
  --stats-success-soft: rgba(var(--v-theme-success), 0.18);
}

.stats-shell {
  max-width: 1560px;
  margin: 0 auto;
  padding: 16px 20px 32px;
  color: var(--stats-text);
  font-family:
    "SF Pro Display", "SF Pro Text", -apple-system, BlinkMacSystemFont,
    "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC",
    "Microsoft YaHei", sans-serif;
}

.loading-wrap {
  display: flex;
  justify-content: center;
  padding: 80px 0;
}

/* Topbar & AstrBot 4.30 PluginWorkspace-style tabs */
.page-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 20px;
}

.page-topbar__left {
  display: flex;
  align-items: center;
  min-width: 0;
}

.page-topbar__right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.plugin-tabs {
  align-items: center;
  display: inline-flex;
  gap: 2px;
  flex-wrap: wrap;
}

.plugin-tab {
  align-items: center;
  background: transparent;
  border: 1px solid transparent;
  border-radius: var(--astrbot-radius-control);
  color: rgba(var(--v-theme-on-surface), 0.58);
  cursor: pointer;
  display: inline-flex;
  font-family: inherit;
  font-size: 0.8125rem;
  font-weight: 500;
  gap: 6px;
  height: 34px;
  padding: 0 12px;
  transition: background-color 0.16s ease, border-color 0.16s ease, color 0.16s ease;
}

.plugin-tab:hover {
  background: rgba(var(--v-theme-on-surface), 0.045);
  color: rgba(var(--v-theme-on-surface), 0.8);
}

.plugin-tab--active {
  background: var(--stats-card);
  border-color: var(--stats-card-border);
  box-shadow: var(--stats-card-shadow);
  color: rgba(var(--v-theme-on-surface), 0.9);
  font-weight: 600;
}

.plugin-tab--active:hover {
  background: var(--stats-card);
  color: rgba(var(--v-theme-on-surface), 0.95);
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 11px;
  border-radius: var(--astrbot-radius-pill);
  border: 1px solid var(--stats-card-border);
  background: var(--stats-card);
  box-shadow: var(--stats-card-shadow);
  color: var(--stats-muted);
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
}

.status-pill--primary {
  background: var(--stats-soft);
  border-color: transparent;
  box-shadow: none;
  color: rgb(var(--v-theme-primary));
}

.status-pill--muted {
  color: var(--stats-subtle);
}

.action-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 14px;
  border: 0;
  border-radius: var(--astrbot-radius-control);
  background: var(--stats-soft);
  color: rgb(var(--v-theme-primary));
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.16s ease, opacity 0.16s ease;
}

.action-btn:hover:not(:disabled) {
  background: var(--stats-soft-strong);
}

.action-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.spin-icon {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

/* Shared StatsPage card & grid primitives */
.stat-card {
  border: 1px solid var(--stats-card-border);
  border-radius: var(--astrbot-radius-card);
  background: var(--stats-card);
  box-shadow: var(--stats-card-shadow);
}

.overview-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}

.panel-grid {
  display: grid;
  grid-template-columns: 1.6fr 0.9fr;
  gap: 20px;
  margin-bottom: 20px;
  align-items: stretch;
}

.panel-grid--equal {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.panel-grid > * {
  min-width: 0;
  width: 100%;
}

.overview-card {
  isolation: isolate;
  overflow: hidden;
  padding: 20px 20px 18px;
  position: relative;
}

.card-icon {
  align-items: center;
  bottom: -20px;
  color: rgb(var(--v-theme-primary));
  display: inline-flex;
  height: 96px;
  justify-content: center;
  opacity: 0.09;
  pointer-events: none;
  position: absolute;
  right: -18px;
  width: 96px;
  z-index: -1;
}

.stats-page.is-dark .card-icon {
  opacity: 0.14;
}

.overview-card .card-label,
.overview-card .card-value,
.overview-card .card-note {
  position: relative;
  z-index: 1;
}

.card-label {
  color: var(--stats-muted);
  font-size: 13px;
  font-weight: 500;
}

.card-value {
  margin-top: 8px;
  font-size: clamp(24px, 2vw, 34px);
  line-height: 1.1;
  font-weight: 700;
  letter-spacing: -0.03em;
}

.card-note {
  margin-top: 8px;
  color: var(--stats-subtle);
  font-size: 12px;
  line-height: 1.5;
}

.panel-card {
  padding: 22px;
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 18px;
  flex-wrap: wrap;
}

.card-head.compact {
  margin-bottom: 14px;
}

.section-toolbar {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.section-title {
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.3;
  margin: 0;
  overflow-wrap: anywhere;
}

.section-subtitle {
  margin-top: 4px;
  color: var(--stats-muted);
  font-size: 13px;
}

.section-metric {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.metric-label {
  color: var(--stats-subtle);
  font-size: 12px;
}

.metric-value {
  font-size: 22px;
  font-weight: 650;
  letter-spacing: -0.02em;
}

/* Pill segmented switch from StatsPage */
.range-switch {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  border: 1px solid var(--stats-border);
  border-radius: var(--astrbot-radius-pill);
  background: var(--stats-surface);
  flex-wrap: wrap;
}

.stats-page.is-dark .range-switch {
  border-color: var(--stats-border-strong);
}

.range-chip {
  border: 0;
  border-radius: var(--astrbot-radius-pill);
  background: transparent;
  color: var(--stats-muted);
  padding: 7px 14px;
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.18s ease, color 0.18s ease;
}

.range-chip:hover:not(.active) {
  color: var(--stats-text);
}

.range-chip.active {
  background: var(--stats-soft);
  color: rgb(var(--v-theme-primary));
}

.stats-page.is-dark .range-chip.active {
  background: var(--stats-soft-strong);
}

/* Key-value rows from StatsPage */
.meta-list {
  display: grid;
  min-width: 0;
}

.meta-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid var(--stats-border);
  font-size: 14px;
  min-width: 0;
}

.stats-page.is-dark .meta-row {
  border-bottom-color: var(--stats-border-strong);
}

.meta-row:last-child {
  border-bottom: 0;
  padding-bottom: 2px;
}

.meta-row:first-child {
  padding-top: 2px;
}

.meta-row__label {
  color: var(--stats-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.meta-row__value {
  color: var(--stats-text);
  font-weight: 600;
  flex: 0 0 auto;
}

.empty-state {
  color: var(--stats-muted);
  font-size: 14px;
  padding: 20px 0;
}

.empty-state.centered {
  text-align: center;
  padding: 48px 0;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px;
}

@media (max-width: 1080px) {
  .overview-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .panel-grid,
  .panel-grid--equal {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .stats-shell {
    padding: 12px 10px 24px;
  }

  .overview-grid {
    grid-template-columns: 1fr;
  }

  .panel-card {
    padding: 18px;
    border-radius: 14px;
  }

  .section-metric {
    align-items: flex-start;
  }
}
</style>
