<script setup>
import { onMounted, reactive, ref } from "vue";
import { useRoute } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  Search,
  Plus,
  Refresh,
  Upload,
  Grid,
  List,
} from "@element-plus/icons-vue";
import api from "../api";
import { useAuth } from "../stores/auth";
import BookCover from "../components/BookCover.vue";
import BookAvailability from "../components/BookAvailability.vue";
const auth = useAuth(),
  route = useRoute();
const books = ref([]),
  categories = ref([]),
  total = ref(0);
const loading = ref(false),
  failed = ref(false),
  saving = ref(false),
  uploading = ref(false);
const viewMode = ref("grid"),
  dialog = ref(false),
  detail = ref(null),
  formRef = ref(),
  fileInput = ref();
const filters = reactive({
  q: "",
  category_id: null,
  active: null,
  page: 1,
  page_size: 10,
});
const form = reactive({});
const rules = {
  title: [{ required: true, message: "请输入图书名称" }],
  author: [{ required: true, message: "请输入作者" }],
  isbn: [{ required: true, message: "请输入 ISBN" }],
  category_id: [{ required: true, message: "请选择分类" }],
};
/** 加载分页馆藏，保留当前筛选条件。 */
async function load(reset = false) {
  if (reset) filters.page = 1;
  loading.value = true;
  failed.value = false;
  try {
    const data = await api.get("/books", { params: filters });
    books.value = data.items;
    total.value = data.total;
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
/** 打开编辑窗口，库存只提交总册数。 */
function edit(book = null) {
  Object.keys(form).forEach((key) => delete form[key]);
  Object.assign(
    form,
    {
      id: null,
      title: "",
      author: "",
      isbn: "",
      publisher: "",
      publish_date: null,
      category_id: null,
      cover: "",
      description: "",
      total_copies: 1,
      active: true,
    },
    book || {},
  );
  dialog.value = true;
}
/** 校验并保存书目。 */
async function save() {
  if (
    uploading.value ||
    saving.value ||
    !(await formRef.value.validate().catch(() => false))
  )
    return;
  saving.value = true;
  const payload = Object.fromEntries(
    [
      "title",
      "author",
      "isbn",
      "publisher",
      "publish_date",
      "category_id",
      "cover",
      "description",
      "total_copies",
      "active",
    ].map((key) => [key, form[key]]),
  );
  try {
    if (form.id) await api.put(`/books/${form.id}`, payload);
    else await api.post("/books", payload);
    ElMessage.success("图书保存成功");
    dialog.value = false;
    await load();
  } catch {
    /* 保留表单便于纠正。 */
  } finally {
    saving.value = false;
  }
}
/** 上传封面，前后端均校验大小和类型。 */
async function upload(event) {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  if (
    !["image/jpeg", "image/png", "image/webp"].includes(file.type) ||
    file.size > 5 * 1024 * 1024
  )
    return ElMessage.warning("请选择 5 MB 以内的 JPEG、PNG 或 WebP 图片");
  uploading.value = true;
  try {
    const body = new FormData();
    body.append("file", file);
    form.cover = (await api.post("/uploads", body)).url;
  } catch {
    /* 上传失败保留原封面。 */
  } finally {
    uploading.value = false;
  }
}
/** 有历史的书目由后端下架，否则删除。 */
async function remove(book) {
  try {
    await ElMessageBox.confirm(
      `确认删除《${book.title}》？如有借阅历史将自动下架并保留记录。`,
      "图书处理",
      { type: "warning", confirmButtonText: "确认", cancelButtonText: "取消" },
    );
    const result = await api.delete(`/books/${book.id}`);
    ElMessage.success(result.message);
    if (books.value.length === 1 && filters.page > 1) filters.page--;
    await load();
  } catch {
    /* 取消或失败不修改列表。 */
  }
}
/** 提交借阅申请，名额及重复申请由后端统一校验。 */
async function borrow(book) {
  try {
    await ElMessageBox.confirm(
      `申请借阅《${book.title}》？确认借出后借期为 30 天，待审批申请占用借阅名额。`,
      "借阅申请",
      { confirmButtonText: "提交申请", cancelButtonText: "取消" },
    );
    await api.post("/loans", { book_id: book.id });
    ElMessage.success("申请已提交，请等待管理员审批");
    await load();
  } catch {
    /* 统一拦截器展示业务提示。 */
  }
}
onMounted(async () => {
  try {
    categories.value = await api.get("/categories");
  } catch {
    /* 图书列表提供独立重试。 */
  }
  await load();
  if (route.query.create && auth.isAdmin) edit();
});
</script>
<template>
  <section class="panel">
    <div class="toolbar">
      <div class="filter-group">
        <el-input
          v-model="filters.q"
          placeholder="搜索书名、作者或 ISBN"
          :prefix-icon="Search"
          clearable
          @keyup.enter="load(true)"
          @clear="load(true)"
        />
        <el-select
          v-model="filters.category_id"
          placeholder="全部分类"
          clearable
          @change="load(true)"
          ><el-option
            v-for="c in categories"
            :key="c.id"
            :label="c.name"
            :value="c.id"
        /></el-select>
        <el-select
          v-if="auth.isAdmin"
          v-model="filters.active"
          placeholder="全部状态"
          clearable
          @change="load(true)"
          ><el-option label="已上架" :value="true" /><el-option
            label="已下架"
            :value="false"
        /></el-select>
        <el-button :icon="Search" @click="load(true)">搜索</el-button>
      </div>
      <div class="toolbar-actions">
        <el-button-group
          ><el-button
            :type="viewMode === 'grid' ? 'primary' : 'default'"
            :icon="Grid"
            aria-label="卡片视图"
            :aria-pressed="viewMode === 'grid'"
            @click="viewMode = 'grid'" /><el-button
            :type="viewMode === 'list' ? 'primary' : 'default'"
            :icon="List"
            aria-label="列表视图"
            :aria-pressed="viewMode === 'list'"
            @click="viewMode = 'list'" /></el-button-group
        ><el-button
          v-if="auth.isAdmin"
          type="primary"
          :icon="Plus"
          @click="edit()"
          >新增图书</el-button
        >
      </div>
    </div>
    <div class="list-summary">
      共 <strong>{{ total }}</strong> 种图书
    </div>
    <el-alert v-if="failed" title="图书加载失败" type="error" :closable="false"
      ><el-button text :icon="Refresh" @click="load()"
        >重试</el-button
      ></el-alert
    >
    <div v-loading="loading" class="list-body">
      <div v-if="viewMode === 'grid'" class="book-grid">
        <article v-for="book in books" :key="book.id" class="book-card">
          <button
            class="cover-button"
            :aria-label="'查看' + book.title"
            @click="detail = book"
          >
            <BookCover :book="book" large />
          </button>
          <div class="book-card-info">
            <span class="category-label">{{ book.category_name }}</span>
            <h3 :title="book.title">
              <button @click="detail = book">{{ book.title }}</button>
            </h3>
            <p>{{ book.author }}</p>
            <div class="book-stock">
              <BookAvailability :book="book" />
              <small
                >{{ book.available_copies }} / {{ book.total_copies }} 册</small
              >
            </div>
            <div class="book-actions">
              <template v-if="auth.isAdmin"
                ><el-button size="small" @click="edit(book)">编辑图书</el-button
                ><el-button
                  size="small"
                  text
                  type="danger"
                  @click="remove(book)"
                  >删除 / 下架</el-button
                ></template
              ><el-button
                v-else
                type="primary"
                plain
                size="small"
                :disabled="!book.active || book.available_copies < 1"
                @click="borrow(book)"
                >申请借阅</el-button
              >
            </div>
          </div>
        </article>
      </div>
      <el-table v-else :data="books"
        ><el-table-column label="图书" min-width="230"
          ><template #default="{ row }"
            ><div class="book-cell">
              <BookCover :book="row" />
              <div>
                <button class="text-link" @click="detail = row">
                  {{ row.title }}</button><small>{{ row.author }}</small>
              </div>
            </div></template
          ></el-table-column
        ><el-table-column
          prop="isbn"
          label="ISBN"
          width="155"
        /><el-table-column
          prop="category_name"
          label="分类"
          width="120"
        /><el-table-column label="库存" width="100"
          ><template #default="{ row }"
            >{{ row.available_copies }} / {{ row.total_copies }}</template
          ></el-table-column
        ><el-table-column label="状态" width="108"
          ><template #default="{ row }"
            ><BookAvailability :book="row" /></template></el-table-column
        ><el-table-column label="操作" min-width="170"
          ><template #default="{ row }"
            ><template v-if="auth.isAdmin"
              ><el-button text type="primary" @click="edit(row)">编辑</el-button
              ><el-button text type="danger" @click="remove(row)"
                >删除 / 下架</el-button
              ></template
            ><el-button
              v-else
              text
              type="primary"
              :disabled="!row.active || !row.available_copies"
              @click="borrow(row)"
              >申请借阅</el-button
            ></template
          ></el-table-column
        ></el-table
      >
      <el-empty
        v-if="!loading && !failed && !books.length && viewMode === 'grid'"
        description="没有找到符合条件的图书"
      />
    </div>
    <el-pagination
      v-model:current-page="filters.page"
      :page-size="filters.page_size"
      :total="total"
      layout="total, prev, pager, next"
      @current-change="load()"
    />
  </section>
  <el-dialog
    v-model="dialog"
    :title="form.id ? '编辑图书' : '新增图书'"
    width="720px"
    destroy-on-close
    ><el-form ref="formRef" :model="form" :rules="rules" label-position="top"
      ><div class="form-grid">
        <el-form-item label="图书名称" prop="title"
          ><el-input v-model="form.title" maxlength="200" /></el-form-item
        ><el-form-item label="ISBN" prop="isbn"
          ><el-input v-model="form.isbn" maxlength="30" /></el-form-item
        ><el-form-item label="作者" prop="author"
          ><el-input v-model="form.author" maxlength="100" /></el-form-item
        ><el-form-item label="分类" prop="category_id"
          ><el-select v-model="form.category_id" placeholder="请选择分类"
            ><el-option
              v-for="c in categories"
              :key="c.id"
              :label="c.name"
              :value="c.id" /></el-select></el-form-item
        ><el-form-item label="出版社"
          ><el-input v-model="form.publisher" maxlength="100" /></el-form-item
        ><el-form-item label="出版日期"
          ><el-date-picker
            v-model="form.publish_date"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期" /></el-form-item
        ><el-form-item label="总册数"
          ><el-input-number
            v-model="form.total_copies"
            :min="1"
            :max="10000" /></el-form-item
        ><el-form-item label="上架状态"
          ><el-switch
            v-model="form.active"
            active-text="上架"
            inactive-text="下架"
        /></el-form-item>
      </div>
      <el-form-item label="图书封面"
        ><div class="upload-row">
          <img v-if="form.cover" :src="form.cover" alt="封面预览" /><input
            ref="fileInput"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            hidden
            @change="upload"
          /><el-button
            :icon="Upload"
            :loading="uploading"
            @click="fileInput.click()"
            >上传封面</el-button
          ><el-button v-if="form.cover" text @click="form.cover = ''"
            >移除</el-button
          ><span class="muted">JPEG / PNG / WebP，最大 5 MB</span>
        </div></el-form-item
      ><el-form-item label="图书简介"
        ><el-input
          v-model="form.description"
          type="textarea"
          :rows="3"
          maxlength="10000"
          show-word-limit /></el-form-item></el-form
    ><template #footer
      ><el-button @click="dialog = false">取消</el-button
      ><el-button
        type="primary"
        :loading="saving"
        :disabled="uploading"
        @click="save"
        >保存图书</el-button
      ></template
    ></el-dialog
  >
  <el-dialog
    :model-value="!!detail"
    title="图书详情"
    width="660px"
    @close="detail = null"
    ><div v-if="detail" class="book-detail">
      <BookCover :book="detail" large />
      <div>
        <el-tag>{{ detail.category_name }}</el-tag>
        <h2>{{ detail.title }}</h2>
        <p>{{ detail.author }} 著</p>
        <p class="muted">
          {{ detail.publisher }} · {{ detail.publish_date || "出版日期未录入" }}
        </p>
        <p class="muted">ISBN：{{ detail.isbn }}</p>
        <div class="book-stock detail-stock">
          <BookAvailability :book="detail" />
          <small
            >库存 {{ detail.available_copies }} /
            {{ detail.total_copies }} 册</small
          >
        </div>
      </div>
    </div>
    <p class="book-description">
      {{ detail?.description || "暂无图书简介。" }}
    </p>
    <template #footer
      ><el-button @click="detail = null">关闭</el-button
      ><el-button
        v-if="!auth.isAdmin && detail"
        type="primary"
        :disabled="!detail.active || !detail.available_copies"
        @click="borrow(detail)"
        >申请借阅</el-button
      ></template
    ></el-dialog
  >
</template>
