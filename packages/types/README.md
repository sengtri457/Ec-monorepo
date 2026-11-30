# 🏷️ @ec/types

<div align="center">

[![TypeScript](https://img.shields.io/badge/TypeScript-5.0-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

<p align="center">
  <strong>Shared Domain Models & API Contracts for Clothes™</strong><br />
  Single source of truth for TypeScript types across the frontend applications and microservice interfaces.
</p>

</div>

---

## 📖 Overview

`@ec/types` contains shared TypeScript type definitions, domain interfaces, and API payload contracts consumed by `@ec/web`, `@ec/admin`, and shared packages. It ensures full compile-time type safety across the frontend monorepo.

---

## 📂 Core Domain Types

| Category | Exported Types | Description |
| :--- | :--- | :--- |
| **Catalog** | `Product`, `ProductVariant`, `Audience`, `Department`, `Subcategory` | Garment metadata, stock levels, variants, fabrics, and categorization |
| **Cart & Wishlist** | `CartItem`, `WishlistItem` | Shopping cart items, variant selections, max stock limits |
| **Order & Checkout** | `Order`, `OrderItem`, `OrderStatus`, `Customer`, `ShippingMethod`, `PaymentMethod` | Multi-step checkout payload, order lifecycle statuses, customer details |
| **Delivery & Dispatch**| `DeliveryTracking`, `Shipment`, `RiderCoordinates`, `RouteStep` | Live delivery tracking, courier coordinates, route polylines, ETA |
| **Payments** | `PaymentRecord`, `PaymentStatus`, `KhqrPayload` | Bakong KHQR transaction data, payment statuses, hash verification |

---

## 🛠️ Usage

```typescript
import type { Product, Order, OrderStatus, PaymentMethod } from "@ec/types";

function processOrder(order: Order): OrderStatus {
  console.log(`Processing order ${order.orderNumber} via ${order.paymentMethod}`);
  return "CONFIRMED";
}
```

---

## 🧪 Quality Assurance

```bash
# Verify TypeScript compilation
pnpm --filter @ec/types typecheck
```
