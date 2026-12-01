<script setup>
import { onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Search, Plus } from "@element-plus/icons-vue";
import api from "../api";
const rows = ref([]),
  total = ref(0),
  loading = ref(false),
  failed = ref(false),
  saving = ref(false),
  dialog = ref(false),
  formRef = ref();
const filters = reactive({ q: "", page: 1, page_size: 10 }),
  form = reactive({});
const rules = {
  username: [
    {
      required: true,
      pattern: /^[a-zA-Z0-9_]{3,50}$/,
      message: "账号为 3 至 50 位字母、数字或下划线",
    },
  ],
  name: [{ required: true, message: "请输入读者姓名" }],
};
/** 分页搜索读者。 */
async function load(reset = false) {
  if (reset) filters.page = 1;
  loading.value = true;
  failed.value = false;
  try {
    const data = await api.get("/users", { params: filters });
    rows.value = data.items;
    total.value = data.total;
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
/** 创建编辑副本，取消时不影响列表。 */
function edit(row = null) {
  Object.assign(
    form,
    { id: null, username: "", name: "", phone: "", email: "", active: true },
    row || {},
  );
  dialog.value = true;
}
/** 保存读者资料及启停状态。 */
async function save() {
  if (saving.value || !(await formRef.value.validate().catch(() => false)))
    return;
  saving.value = true;
  const body = Object.fromEntries(
    ["username", "name", "phone", "email", "active"].map((key) => [
      key,
      form[key],
    ]),
  );
  try {
    if (form.id) await api.put(`/users/${form.id}`, body);
    else await api.post("/users", body);
    ElMessage.success(
      form.id ? "读者资料已更新" : "读者已创建，初始密码为 123456",
    );
    dialog.value = false;
    await load();
  } catch {
    /* 请求拦截器展示错误。 */
  } finally {
    saving.value = false;
  }
}
/** 确认后重置读者密码。 */
async function reset(row) {
  try {
    await ElMessageBox.confirm(
      `将 ${row.name} 的密码重置为 123456？`,
      "重置密码",
      {
        type: "warning",
        confirmButtonText: "确认重置",
        cancelButtonText: "取消",
      },
    );
    await api.post(`/users/${row.id}/reset-password`);
    ElMessage.success("密码已重置为 123456");
  } catch {
    /* 取消无需提示。 */
  }
}
onMounted(() => load());
</script>
<template>
  <section class="panel">
    <div class="toolbar">
      <div class="filter-group">
        <el-input
          v-model="filters.q"
          :prefix-icon="Search"
          placeholder="搜索姓名、账号或手机号"
          clearable
          @keyup.enter="load(true)"
          @clear="load(true)"
        /><el-button :icon="Search" @click="load(true)">搜索</el-button>
      </div>
      <el-button type="primary" :icon="Plus" @click="edit()"
        >新增读者</el-button
      >
    </div>
    <el-alert
      v-if="failed"
      title="读者加载失败，请重新搜索。"
      type="error"
      :closable="false"
    /><el-table v-loading="loading" :data="rows"
      ><el-table-column label="读者" min-width="150"
        ><template #default="{ row }"
          ><div class="reader-cell">
            <span class="avatar">{{ row.name.slice(-2) }}</span>
            <div>
              <strong>{{ row.name }}</strong
              ><small>{{ row.username }}</small>
            </div>
          </div></template
        ></el-table-column
      ><el-table-column
        prop="phone"
        label="联系电话"
        min-width="140"
      /><el-table-column
        prop="email"
        label="电子邮箱"
        min-width="200"
      /><el-table-column label="状态" width="100"
        ><template #default="{ row }"
          ><el-tag :type="row.active ? 'success' : 'info'" round>{{
            row.active ? "正常" : "已停用"
          }}</el-tag></template
        ></el-table-column
      ><el-table-column label="创建日期" width="120"
        ><template #default="{ row }">{{
          row.created_at.slice(0, 10)
        }}</template></el-table-column
      ><el-table-column label="操作" width="185"
        ><template #default="{ row }"
          ><el-button text type="primary" @click="edit(row)">编辑</el-button
          ><el-button text type="warning" @click="reset(row)"
            >重置密码</el-button
          ></template
        ></el-table-column
      ></el-table
    ><el-pagination
      v-model:current-page="filters.page"
      v-model:page-size="filters.page_size"
      :page-sizes="[10, 20, 50]"
      :total="total"
      layout="total, sizes, prev, pager, next"
      @current-change="load()"
      @size-change="load(true)"
    />
  </section>
  <el-dialog
    v-model="dialog"
    :title="form.id ? '编辑读者' : '新增读者'"
    width="520px"
    destroy-on-close
    ><el-form ref="formRef" :model="form" :rules="rules" label-position="top"
      ><div class="form-grid">
        <el-form-item label="登录账号" prop="username"
          ><el-input v-model="form.username" maxlength="50" /></el-form-item
        ><el-form-item label="读者姓名" prop="name"
          ><el-input v-model="form.name" maxlength="50" /></el-form-item
        ><el-form-item label="联系电话"
          ><el-input v-model="form.phone" maxlength="30" /></el-form-item
        ><el-form-item label="电子邮箱"
          ><el-input v-model="form.email" maxlength="100"
        /></el-form-item>
      </div>
      <el-form-item label="账号状态"
        ><el-switch
          v-model="form.active"
          active-text="正常"
          inactive-text="停用" /></el-form-item
      ><el-alert
        :title="
          form.id
            ? '停用后无法登录及新申请，管理员仍可为其办理归还。'
            : '新账号初始密码统一为 123456。'
        "
        type="info"
        :closable="false" /></el-form
    ><template #footer
      ><el-button @click="dialog = false">取消</el-button
      ><el-button type="primary" :loading="saving" @click="save"
        >保存读者</el-button
      ></template
    ></el-dialog
  >
</template>
