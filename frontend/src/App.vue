<script setup>
import { computed, onMounted, onUnmounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  Collection,
  DataAnalysis,
  FolderOpened,
  User,
  Reading,
  Setting,
  SwitchButton,
  Bell,
} from "@element-plus/icons-vue";
import { useAuth } from "./stores/auth";

const auth = useAuth();
const route = useRoute();
const router = useRouter();
const menu = computed(() => [
  { path: "/", name: "首页概览", icon: DataAnalysis },
  {
    path: "/books",
    name: auth.isAdmin ? "图书馆藏" : "发现图书",
    icon: Collection,
  },
  ...(auth.isAdmin
    ? [
        { path: "/categories", name: "分类管理", icon: FolderOpened },
        { path: "/readers", name: "读者管理", icon: User },
      ]
    : []),
  {
    path: "/loans",
    name: auth.isAdmin ? "借阅管理" : "我的借阅",
    icon: Reading,
  },
  { path: "/profile", name: "个人中心", icon: Setting },
]);

/** 清除身份并回到登录页。 */
function logout() {
  auth.logout();
  router.push("/login");
}
onMounted(() => window.addEventListener("library:unauthorized", logout));
onUnmounted(() => window.removeEventListener("library:unauthorized", logout));
</script>

<template>
  <router-view v-if="route.path === '/login'" />
  <div v-else class="app-shell">
    <aside class="sidebar">
      <router-link class="brand" to="/" aria-label="知阅首页"
        ><span class="brand-icon"
          ><el-icon><Reading /></el-icon></span
        ><span>知阅<span class="brand-en">LIBRARY</span></span></router-link
      >
      <nav aria-label="主导航">
        <router-link
          v-for="item in menu"
          :key="item.path"
          :to="item.path"
          :aria-label="item.name"
          :title="item.name"
          class="nav-item"
          :class="{ selected: route.path === item.path }"
          ><el-icon><component :is="item.icon" /></el-icon
          ><span>{{ item.name }}</span></router-link
        >
      </nav>
      <div class="sidebar-bookplate" aria-hidden="true">
        <el-icon><Collection /></el-icon>
        <span>知阅藏书</span>
      </div>
      <button
        class="sidebar-account"
        aria-label="个人中心"
        @click="router.push('/profile')"
      >
        <span class="avatar">{{ auth.user?.name?.slice(-2) }}</span><span
          ><strong>{{ auth.user?.name }}</strong
          ><small>{{ auth.isAdmin ? "系统管理员" : "图书馆读者" }}</small></span
        ><el-icon><Setting /></el-icon>
      </button>
    </aside>
    <div class="main-shell">
      <header class="topbar">
        <div class="breadcrumb">
          <span class="breadcrumb-root">知阅图书管理系统 <span>/</span></span>
          <strong>{{ route.meta.title }}</strong>
        </div>
        <div class="top-actions">
          <router-link
            to="/loans"
            class="notification"
            aria-label="查看借阅记录"
            ><el-icon><Bell /></el-icon></router-link
          ><span class="role-label">{{
            auth.isAdmin ? "管理员工作台" : "读者空间"
          }}</span
          ><el-button text :icon="SwitchButton" @click="logout">退出</el-button>
        </div>
      </header>
      <main class="page-content">
        <div class="page-heading">
          <div>
            <h1>{{ route.meta.title }}</h1>
            <p>{{ route.meta.subtitle }}</p>
          </div>
          <span class="today">{{
            new Date().toLocaleDateString("zh-CN", {
              year: "numeric",
              month: "long",
              day: "numeric",
              weekday: "long",
            })
          }}</span>
        </div>
        <router-view />
      </main>
    </div>
  </div>
</template>
