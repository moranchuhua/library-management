// 管理当前账号及令牌，刷新页面时从服务端重新校验身份。
import { defineStore } from "pinia";
import { computed, ref } from "vue";
import api from "../api";

export const useAuth = defineStore("auth", () => {
  const user = ref(null);
  const token = ref(localStorage.getItem("library_token") || "");
  const ready = ref(false);
  const isAdmin = computed(() => user.value?.role === "admin");

  /** 加载当前账号，失效时清理会话。 */
  async function restore() {
    if (!token.value) {
      ready.value = true;
      return;
    }
    try {
      user.value = await api.get("/auth/me");
    } catch {
      logout();
    } finally {
      ready.value = true;
    }
  }
  /** 登录成功后持久化令牌。 */
  async function login(form) {
    const data = await api.post("/auth/login", form);
    user.value = data.user;
    token.value = data.token;
    localStorage.setItem("library_token", data.token);
    ready.value = true;
  }
  /** 退出系统，清除本地身份信息。 */
  function logout() {
    token.value = "";
    user.value = null;
    localStorage.removeItem("library_token");
  }
  return { user, token, ready, isAdmin, restore, login, logout };
});
