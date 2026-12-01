# 知阅图书管理系统前端

采用 Vue 3 + Element Plus + Vue Router + Pinia + Axios + ECharts。

从本目录执行：

```powershell
npm ci --cache .npm-cache
npm run dev
```

开发地址：http://127.0.0.1:5173。`/api` 和 `/uploads` 代理到 FastAPI 的 8000 端口。

`npm run build` 生成 `dist` 目录。生产部署需要配置 Vue history 回退和后端反向代理。

完整数据库配置、初始化步骤、测试账号和演示流程见项目根目录 README.md。
