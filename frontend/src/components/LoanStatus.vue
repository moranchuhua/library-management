<script setup>
// 借阅状态在首页与记录页采用一致的中文标签。
defineProps({ loan: { type: Object, required: true } });
const labels = {
  pending: "待审批",
  borrowed: "借阅中",
  returned: "已归还",
  rejected: "已驳回",
  cancelled: "已取消",
};
const tones = {
  pending: "borrowed",
  borrowed: "current",
  returned: "available",
  rejected: "danger",
  cancelled: "neutral",
};
</script>
<template>
  <span
    class="status-badge"
    :class="'status-' + (loan.overdue ? 'danger' : tones[loan.status])"
  >
    {{ loan.overdue ? "已逾期" : labels[loan.status] }}
  </span>
</template>
