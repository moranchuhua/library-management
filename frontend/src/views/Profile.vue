<script setup>
import { reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import api from "../api";
import { useAuth } from "../stores/auth";
const auth = useAuth();
const profile = reactive({
  name: auth.user.name,
  phone: auth.user.phone,
  email: auth.user.email,
});
const password = reactive({ old_password: "", new_password: "", confirm: "" });
const profileRef = ref(),
  passwordRef = ref(),
  saving = ref(false),
  changing = ref(false);
const passwordRules = {
  old_password: [{ required: true, message: "请输入原密码" }],
  new_password: [
    { required: true, min: 6, max: 128, message: "新密码为 6 至 128 位" },
  ],
  confirm: [
    {
      validator: (rule, value, callback) =>
        value === password.new_password
          ? callback()
          : callback(new Error("两次输入的密码不一致")),
      trigger: "blur",
    },
  ],
};
/** 保存本人资料并更新导航栏显示。 */
async function save() {
  if (saving.value || !(await profileRef.value.validate().catch(() => false)))
    return;
  saving.value = true;
  try {
    auth.user = await api.put("/auth/profile", profile);
    ElMessage.success("个人资料已保存");
  } catch {
    /* 保留表单。 */
  } finally {
    saving.value = false;
  }
}
/** 校验两次密码后提交修改。 */
async function changePassword() {
  if (
    changing.value ||
    !(await passwordRef.value.validate().catch(() => false))
  )
    return;
  changing.value = true;
  try {
    await api.put("/auth/password", {
      old_password: password.old_password,
      new_password: password.new_password,
    });
    ElMessage.success("密码修改成功");
    passwordRef.value.resetFields();
  } catch {
    /* 保留输入。 */
  } finally {
    changing.value = false;
  }
}
</script>
<template>
  <div class="profile-grid">
    <section class="panel profile-summary">
      <span class="avatar large-avatar">{{ auth.user.name.slice(-2) }}</span>
      <h2>{{ auth.user.name }}</h2>
      <p class="muted">{{ auth.user.username }}</p>
      <el-tag round>{{ auth.isAdmin ? "系统管理员" : "图书馆读者" }}</el-tag>
    </section>
    <div>
      <section class="panel profile-form">
        <h3>个人资料</h3>
        <p class="muted">更新你的姓名和联系方式</p>
        <el-form
          ref="profileRef"
          :model="profile"
          label-position="top"
          @submit.prevent="save"
          ><el-form-item
            label="姓名"
            prop="name"
            :rules="[{ required: true, message: '请输入姓名' }]"
            ><el-input v-model="profile.name" maxlength="50"
          /></el-form-item>
          <div class="form-grid">
            <el-form-item label="联系电话"
              ><el-input v-model="profile.phone" maxlength="30" /></el-form-item
            ><el-form-item label="电子邮箱"
              ><el-input v-model="profile.email" maxlength="100"
            /></el-form-item>
          </div>
          <el-button type="primary" native-type="submit" :loading="saving"
            >保存资料</el-button
          ></el-form
        >
      </section>
      <section class="panel profile-form">
        <h3>修改密码</h3>
        <p class="muted">请输入原密码并设置新的登录密码</p>
        <el-form
          ref="passwordRef"
          :model="password"
          :rules="passwordRules"
          label-position="top"
          @submit.prevent="changePassword"
          ><el-form-item label="原密码" prop="old_password"
            ><el-input
              v-model="password.old_password"
              type="password"
              show-password
              autocomplete="current-password"
          /></el-form-item>
          <div class="form-grid">
            <el-form-item label="新密码" prop="new_password"
              ><el-input
                v-model="password.new_password"
                type="password"
                show-password
                autocomplete="new-password" /></el-form-item
            ><el-form-item label="确认新密码" prop="confirm"
              ><el-input
                v-model="password.confirm"
                type="password"
                show-password
                autocomplete="new-password"
            /></el-form-item>
          </div>
          <el-button type="primary" native-type="submit" :loading="changing"
            >修改密码</el-button
          ></el-form
        >
      </section>
    </div>
  </div>
</template>
