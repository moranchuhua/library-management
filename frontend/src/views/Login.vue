<script setup>
import { reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { Reading, User, Lock, Collection } from "@element-plus/icons-vue";
import { useAuth } from "../stores/auth";
const form = reactive({ username: "", password: "" });
const formRef = ref();
const loading = ref(false);
const auth = useAuth();
const router = useRouter();
const rules = {
  username: [{ required: true, message: "请输入账号", trigger: "blur" }],
  password: [{ required: true, message: "请输入密码", trigger: "blur" }],
};
/** 验证输入并登录，失败提示由统一请求处理器显示。 */
async function submit() {
  if (loading.value || !(await formRef.value.validate().catch(() => false)))
    return;
  loading.value = true;
  try {
    await auth.login(form);
    await router.push("/");
  } catch {
    /* 保留输入以便重试。 */
  } finally {
    loading.value = false;
  }
}
</script>
<template>
  <div class="login-page">
    <section class="login-story">
      <div class="login-brand">
        <el-icon><Reading /></el-icon> 知阅 LIBRARY
      </div>
      <div class="story-content">
        <h2>知阅图书馆</h2>
        <div class="book-art" aria-hidden="true">
          <div class="art-book art-one">
            文学<br /><small>LITERATURE</small>
          </div>
          <div class="art-book art-two">探索<br /><small>DISCOVERY</small></div>
          <div class="art-book art-three">
            知与行<br /><small>KNOWLEDGE</small>
          </div>
          <span class="library-stamp login-stamp">知阅<br />藏书</span>
        </div>
      </div>
    </section>
    <section class="login-form-area">
      <div class="login-card">
        <span class="login-mark"
          ><el-icon><Collection /></el-icon
        ></span>
        <h1>登录知阅</h1>
        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          size="large"
          @submit.prevent="submit"
          ><el-form-item label="登录账号" prop="username"
            ><el-input
              v-model="form.username"
              :prefix-icon="User"
              placeholder="请输入管理员或读者账号"
              autocomplete="username" /></el-form-item
          ><el-form-item label="登录密码" prop="password"
            ><el-input
              v-model="form.password"
              type="password"
              show-password
              :prefix-icon="Lock"
              placeholder="请输入密码"
              autocomplete="current-password" /></el-form-item
          ><el-button
            class="login-submit"
            type="primary"
            native-type="submit"
            :loading="loading"
            >登 录</el-button
          ></el-form
        >
        <p class="login-help">
          账号由管理员统一创建，如需帮助请联系图书管理员。
        </p>
      </div>
    </section>
  </div>
</template>
