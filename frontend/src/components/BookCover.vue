<script setup>
// 无封面时用本地图书装帧占位，避免依赖外部图片地址。
import { computed, ref } from "vue";
const props = defineProps({
  book: { type: Object, required: true },
  large: Boolean,
});
const colors = [
  "#334d40",
  "#743f46",
  "#3e4f5a",
  "#5a5339",
  "#644458",
  "#42605e",
  "#505a37",
  "#694b38",
];
const color = computed(
  () => colors[(props.book.category_id || 1) % colors.length],
);
const failedCover = ref("");
const hasImage = computed(
  () => props.book.cover && props.book.cover !== failedCover.value,
);
</script>
<template>
  <div
    class="book-cover"
    :class="{ large, 'has-image': hasImage }"
    :style="{ '--binding': color }"
  >
    <img
      v-if="hasImage"
      :key="book.cover"
      :src="book.cover"
      :alt="book.title"
      @error="failedCover = $event.target.getAttribute('src')"
    /><template v-else
      ><span class="cover-press">知阅 · 馆藏</span
      ><strong>{{ book.title }}</strong
      ><span class="cover-author">{{ book.author }}</span
      ><span class="cover-line"></span
    ></template>
  </div>
</template>
