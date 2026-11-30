# ⚙️ @ec/typescript-config

<div align="center">

[![TypeScript](https://img.shields.io/badge/TypeScript-5.0-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

<p align="center">
  <strong>Shared TypeScript configurations for the Clothes™ monorepo</strong><br />
  Ensures uniform strict compiler options and module resolution across apps and packages.
</p>

</div>

---

## 📖 Overview

`@ec/typescript-config` exports reusable `tsconfig.json` bases for applications and libraries across the monorepo:

- **`base.json`**: Baseline strict TypeScript configuration with ESNext target, `NodeNext` / `Bundler` module resolution, and strict type checking.
- **`nextjs.json`**: Specialized configuration extending Next.js compiler plugin rules, JSX preservation, and path aliasing.

---

## 🛠️ Usage

### In a Next.js Application (`apps/web` or `apps/admin`)

```json
{
  "extends": "@ec/typescript-config/nextjs.json",
  "compilerOptions": {
    "baseUrl": ".",
    "paths": {
      "@/*": ["./*"]
    }
  },
  "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx", ".next/types/**/*.ts"]
}
```

### In a Shared Library Package (`packages/types` or `packages/map-basemap`)

```json
{
  "extends": "@ec/typescript-config/base.json",
  "compilerOptions": {
    "declaration": true,
    "declarationMap": true
  },
  "include": ["src/**/*"]
}
```
