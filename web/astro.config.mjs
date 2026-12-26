import { defineConfig } from 'astro/config';

export default defineConfig({
  // Tên miền thật, dùng cho canonical, sitemap và ảnh chia sẻ.
  site: process.env.SITE_URL || 'https://thuthuyaqua.vn',
  trailingSlash: 'always',
  build: { format: 'directory', inlineStylesheets: 'always' },
  prefetch: { prefetchAll: true, defaultStrategy: 'hover' },
  devToolbar: { enabled: false },
});
