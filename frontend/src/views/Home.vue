<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from "vue";
import { useRouter } from "vue-router";
import * as echarts from "echarts/core";
import { LineChart, PieChart } from "echarts/charts";
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import {
  Collection,
  User,
  Reading,
  Warning,
  Clock,
  CircleCheck,
  Plus,
  Refresh,
} from "@element-plus/icons-vue";
import api from "../api";
import { useAuth } from "../stores/auth";
import LoanStatus from "../components/LoanStatus.vue";
echarts.use([
  LineChart,
  PieChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  CanvasRenderer,
]);
const auth = useAuth();
const router = useRouter();
const data = ref(null);
const loading = ref(false);
const failed = ref(false);
const trendRef = ref(),
  categoryRef = ref();
let charts = [];
const cards = computed(() => {
  const c = data.value?.counts || {};
  return auth.isAdmin
    ? [
        {
          name: "馆藏图书",
          value: c.book_titles,
          note: `合计 ${c.book_copies || 0} 册馆藏`,
          icon: Collection,
          tone: "teal",
        },
        {
          name: "注册读者",
          value: c.readers,
          note: "共建一个阅读社区",
          icon: User,
          tone: "blue",
        },
        {
          name: "当前在借",
          value: c.borrowed,
          note: `${c.pending || 0} 条申请待审批`,
          icon: Reading,
          tone: "purple",
        },
        {
          name: "逾期待还",
          value: c.overdue,
          note: "请及时联系读者归还",
          icon: Warning,
          tone: "orange",
        },
      ]
    : [
        {
          name: "我的在借",
          value: c.borrowed,
          note: "每人最多占用 5 个借阅名额",
          icon: Reading,
          tone: "teal",
        },
        {
          name: "待审批",
          value: c.pending,
          note: "等待管理员确认借出",
          icon: Clock,
          tone: "blue",
        },
        {
          name: "已归还",
          value: c.returned,
          note: "每本书都留下阅读足迹",
          icon: CircleCheck,
          tone: "purple",
        },
        {
          name: "逾期待还",
          value: c.overdue,
          note: "请到图书馆办理归还",
          icon: Warning,
          tone: "orange",
        },
      ];
});
/** 拉取真实统计，接口失败时提供重试入口。 */
async function load() {
  loading.value = true;
  failed.value = false;
  try {
    data.value = await api.get("/statistics");
    await nextTick();
    draw();
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
/** 根据统计结果绘制借阅趋势与分类环形图。 */
function draw() {
  charts.forEach((chart) => chart.dispose());
  charts = [];
  if (!trendRef.value || !categoryRef.value) return;
  const trend = echarts.init(trendRef.value),
    pie = echarts.init(categoryRef.value);
  const palette = [
    "#365b49",
    "#a17737",
    "#854a53",
    "#75674e",
    "#697b85",
    "#786681",
    "#a0694a",
    "#74794c",
  ];
  const chartText = "#695b49";
  const chartRule = "#e0d4bf";
  const tooltip = {
    confine: true,
    backgroundColor: "#fffaf0",
    borderColor: chartRule,
    textStyle: { color: "#352a20" },
  };
  trend.setOption({
    color: palette,
    tooltip: { ...tooltip, trigger: "axis" },
    grid: { left: 36, right: 22, top: 25, bottom: 30 },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: data.value.trend.map((item) => item.month.slice(5) + "月"),
      axisLine: { lineStyle: { color: chartRule } },
      axisTick: { show: false },
      axisLabel: { color: chartText },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      splitLine: { lineStyle: { color: chartRule, type: "dashed" } },
      axisLabel: { color: chartText },
    },
    series: [
      {
        name: "借出数量",
        type: "line",
        smooth: true,
        symbolSize: 8,
        lineStyle: { width: 3 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: "#365b4938" },
            { offset: 1, color: "#365b4904" },
          ]),
        },
        data: data.value.trend.map((item) => item.count),
      },
    ],
  });
  pie.setOption({
    color: palette,
    tooltip: { ...tooltip, trigger: "item" },
    legend: {
      bottom: 0,
      icon: "circle",
      itemWidth: 9,
      itemHeight: 9,
      textStyle: { color: chartText },
    },
    series: [
      {
        type: "pie",
        radius: ["48%", "70%"],
        center: ["50%", "42%"],
        itemStyle: { borderColor: "#fffaf0", borderWidth: 3, borderRadius: 4 },
        label: { show: false },
        data: data.value.categories,
      },
    ],
  });
  charts = [trend, pie];
}
/** 容器尺寸变化时同步调整图表。 */
function resize() {
  charts.forEach((chart) => chart.resize());
}
onMounted(() => {
  load();
  window.addEventListener("resize", resize);
});
onUnmounted(() => {
  charts.forEach((chart) => chart.dispose());
  window.removeEventListener("resize", resize);
});
</script>
<template>
  <div v-loading="loading">
    <el-alert
      v-if="failed"
      type="error"
      title="首页数据加载失败，请检查后端和数据库连接。"
      :closable="false"
      show-icon
      ><el-button :icon="Refresh" text @click="load"
        >重新加载</el-button
      ></el-alert
    >
    <section class="welcome-banner">
      <div>
        <h2>你好，{{ auth.user?.name }}<span class="hello-dot">。</span></h2>
        <p>
          {{
            auth.isAdmin
              ? "查看馆藏、借阅动态与待处理的归还事项。"
              : "浏览馆藏、申请借阅，或查看手中图书的应还日期。"
          }}
        </p>
        <el-button
          type="primary"
          :icon="auth.isAdmin ? Plus : Reading"
          @click="router.push(auth.isAdmin ? '/books?create=1' : '/books')"
          >{{ auth.isAdmin ? "添加新图书" : "发现好书" }}</el-button><el-button
          @click="router.push('/loans')"
          >{{ auth.isAdmin ? "处理借阅申请" : "查看我的借阅" }}</el-button
        >
      </div>
      <div class="banner-art" aria-hidden="true">
        <div class="library-stamp banner-stamp">知阅<br />藏书</div>
        <div class="banner-book book-a">馆藏<br /><small>CATALOGUE</small></div>
        <div class="banner-book book-b">
          借阅<br /><small>LIBRARY LEDGER</small>
        </div>
      </div>
    </section>
    <div class="stats-grid">
      <div v-for="card in cards" :key="card.name" class="stat-card">
        <div class="stat-top">
          <span>{{ card.name }}</span><span class="stat-icon" :class="card.tone"
            ><el-icon><component :is="card.icon" /></el-icon
          ></span>
        </div>
        <strong>{{ card.value ?? "—" }}</strong><small>{{ card.note }}</small>
      </div>
    </div>
    <div class="chart-grid">
      <section class="panel">
        <div class="panel-heading">
          <div>
            <h3>借阅趋势</h3>
            <p>近六个月{{ auth.isAdmin ? "全馆" : "个人" }}实际借出数量</p>
          </div>
          <span class="soft-label">近 6 个月</span>
        </div>
        <div ref="trendRef" class="chart"></div>
      </section>
      <section class="panel">
        <div class="panel-heading">
          <div>
            <h3>{{ auth.isAdmin ? "馆藏分类分布" : "我的阅读偏好" }}</h3>
            <p>
              {{
                auth.isAdmin ? "按在架书目数量统计" : "按个人借阅记录数量统计"
              }}
            </p>
          </div>
        </div>
        <div ref="categoryRef" class="chart"></div>
        <el-empty
          v-if="data && !data.categories.some((item) => item.value)"
          description="暂无分类数据"
          :image-size="50"
        />
      </section>
    </div>
    <div class="bottom-grid">
      <section class="panel">
        <div class="panel-heading">
          <div>
            <h3>最近借阅动态</h3>
          </div>
          <el-button text type="primary" @click="router.push('/loans')"
            >查看全部</el-button
          >
        </div>
        <el-table :data="data?.recent || []" class="clean-table"
          ><el-table-column
            prop="book_title"
            label="图书名称"
            min-width="160"
            show-overflow-tooltip /><el-table-column
            v-if="auth.isAdmin"
            prop="user_name"
            label="读者"
            width="100" /><el-table-column label="申请日期" width="115"
            ><template #default="{ row }">{{
              row.applied_at?.slice(0, 10)
            }}</template></el-table-column
          ><el-table-column label="状态" width="100"
            ><template #default="{ row }"
              ><LoanStatus :loan="row" /></template></el-table-column
        ></el-table>
      </section>
      <section class="panel due-panel">
        <div class="panel-heading">
          <div>
            <h3>归还提醒</h3>
            <p>优先展示应还时间较早的图书</p>
          </div>
          <el-icon><Clock /></el-icon>
        </div>
        <el-empty
          v-if="!data?.due_soon?.length"
          description="暂无待归还图书"
          :image-size="65"
        />
        <div v-for="loan in data?.due_soon" :key="loan.id" class="due-item">
          <span class="due-book-icon"
            ><el-icon><Reading /></el-icon
          ></span>
          <div>
            <strong>{{ loan.book_title }}</strong><small
              >{{ auth.isAdmin ? loan.user_name + " · " : ""
              }}{{ loan.due_at?.slice(0, 10) }} 应还</small
            >
          </div>
          <LoanStatus v-if="loan.overdue" :loan="loan" />
          <span v-else class="text-teal">{{ loan.remaining_days }} 天</span>
        </div>
      </section>
    </div>
  </div>
</template>
