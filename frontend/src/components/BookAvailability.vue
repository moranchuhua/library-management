<script setup>
import { computed } from "vue";

const props = defineProps({ book: { type: Object, required: true } });
const status = computed(() => {
  if (!props.book.active) return { label: "已下架", tone: "neutral" };
  if (props.book.available_copies > 0) {
    return { label: "可借", tone: "available" };
  }
  return { label: "已借出", tone: "borrowed" };
});
</script>

<template>
  <span class="status-badge" :class="'status-' + status.tone">
    {{ status.label }}
  </span>
</template>
