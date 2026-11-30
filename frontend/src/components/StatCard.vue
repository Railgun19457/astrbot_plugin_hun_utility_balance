<template>
  <section
    class="stat-card overview-card"
    :class="{
      'overview-card--clickable': clickable,
      'overview-card--active': active,
    }"
    :role="clickable ? 'button' : undefined"
    :tabindex="clickable ? 0 : undefined"
    @click="clickable && emit('select')"
    @keydown.enter.prevent="clickable && emit('select')"
    @keydown.space.prevent="clickable && emit('select')"
  >
    <div class="card-icon" aria-hidden="true">
      <v-icon size="88" :icon="icon" />
    </div>
    <div class="card-label">{{ label }}</div>
    <div class="card-value">
      <span>{{ value }}</span>
      <span v-if="unit" class="card-unit">{{ unit }}</span>
    </div>
    <div v-if="meta" class="card-note">{{ meta }}</div>
  </section>
</template>

<script setup>
defineProps({
  label: { type: String, default: "" },
  value: { type: [String, Number], default: "--" },
  unit: { type: String, default: "" },
  meta: { type: String, default: "" },
  icon: { type: String, default: "$dashboard" },
  clickable: { type: Boolean, default: false },
  active: { type: Boolean, default: false },
});

const emit = defineEmits(["select"]);
</script>

<style scoped>
.card-unit {
  font-size: 14px;
  font-weight: 500;
  color: var(--stats-subtle);
  margin-left: 5px;
  letter-spacing: 0;
}

.overview-card--clickable {
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.overview-card--clickable:hover {
  border-color: rgba(var(--v-theme-primary), 0.35);
}

.overview-card--active {
  border-color: rgba(var(--v-theme-primary), 0.45);
  box-shadow: 0 0 0 1px rgba(var(--v-theme-primary), 0.14);
}
</style>
