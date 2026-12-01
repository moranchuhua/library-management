<script setup>
import { onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Plus, Refresh, FolderOpened } from "@element-plus/icons-vue";
import api from "../api";
const rows = ref([]),
  loading = ref(false),
  failed = ref(false),
  dialog = ref(false),
  saving = ref(false),
  formRef = ref();
const form = reactive({ id: null, name: "", description: "" });
/** 加载分类及关联书目数。 */
async function load() {
  loading.value = true;
  failed.value = false;
  try {
    rows.value = await api.get("/categories");
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
/** 打开分类编辑弹窗。 */
function edit(row = null) {
  Object.assign(form, { id: null, name: "", description: "" }, row || {});
  dialog.value = true;
}
/** 保存分类，重名由数据库约束拦截。 */
async function save() {
  if (saving.value || !(await formRef.value.validate().catch(() => false)))
    return;
  saving.value = true;
  try {
    const body = { name: form.name, description: form.description };
    if (form.id) await api.put(`/categories/${form.id}`, body);
    else await api.post("/categories", body);
    dialog.value = false;
    ElMessage.success("分类保存成功");
    await load();
  } catch {
    /* 保留输入。 */
  } finally {
    saving.value = false;
  }
}
/** 删除分类前提示关联限制。 */
async function remove(row) {
  try {
    await ElMessageBox.confirm(
      `确认删除分类“${row.name}”？被图书引用的分类无法删除。`,
      "删除分类",
      { type: "warning", confirmButtonText: "删除", cancelButtonText: "取消" },
    );
    await api.delete(`/categories/${row.id}`);
    ElMessage.success("分类已删除");
    await load();
  } catch {
    /* 保留列表。 */
  }
}
onMounted(load);
</script>
<template>
  <section class="panel">
    <div class="toolbar">
      <div>
        <h3>图书分类</h3>
        <p class="muted">共 {{ rows.length }} 个分类</p>
      </div>
      <div>
        <el-button :icon="Refresh" @click="load">刷新</el-button
        ><el-button type="primary" :icon="Plus" @click="edit()"
          >新增分类</el-button
        >
      </div>
    </div>
    <el-alert
      v-if="failed"
      title="分类加载失败，请刷新重试。"
      type="error"
      :closable="false"
    /><el-table v-loading="loading" :data="rows"
      ><el-table-column label="分类名称" min-width="180"
        ><template #default="{ row }"
          ><span class="category-name"
            ><el-icon><FolderOpened /></el-icon>{{ row.name }}</span
          ></template
        ></el-table-column
      ><el-table-column
        prop="description"
        label="分类说明"
        min-width="250"
      /><el-table-column
        prop="book_count"
        label="书目数量"
        width="120"
      /><el-table-column label="操作" width="180"
        ><template #default="{ row }"
          ><el-button text type="primary" @click="edit(row)">编辑</el-button
          ><el-button text type="danger" @click="remove(row)"
            >删除</el-button
          ></template
        ></el-table-column
      ></el-table
    >
  </section>
  <el-dialog
    v-model="dialog"
    :title="form.id ? '编辑分类' : '新增分类'"
    width="460px"
    destroy-on-close
    ><el-form ref="formRef" :model="form" label-position="top"
      ><el-form-item
        label="分类名称"
        prop="name"
        :rules="[{ required: true, message: '请输入分类名称' }]"
        ><el-input v-model="form.name" maxlength="50" /></el-form-item
      ><el-form-item label="分类说明"
        ><el-input
          v-model="form.description"
          type="textarea"
          :rows="3"
          maxlength="255" /></el-form-item></el-form
    ><template #footer
      ><el-button @click="dialog = false">取消</el-button
      ><el-button type="primary" :loading="saving" @click="save"
        >保存</el-button
      ></template
    ></el-dialog
  >
</template>
