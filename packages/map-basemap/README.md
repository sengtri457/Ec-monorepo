# 🗺️ @ec/map-basemap

<div align="center">

[![TypeScript](https://img.shields.io/badge/TypeScript-5.0-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![MapLibre GL](https://img.shields.io/badge/MapLibre_GL-v6-blue?style=for-the-badge&logo=maplibre&logoColor=white)](https://maplibre.org/)
[![Node.js Test](https://img.shields.io/badge/Node_Test-18_Passed-success?style=for-the-badge&logo=node.js&logoColor=white)](https://nodejs.org/)

<p align="center">
  <strong>Lightweight, high-performance vector basemap utilities for MapLibre GL JS</strong><br />
  Tailored for Cambodia geographic routing, delivery telemetry, and fleet dispatch tracking.
</p>

</div>

---

## 📖 Overview

`@ec/map-basemap` is an internal monorepo package that standardizes MapLibre GL map initialization, style selection, marker rendering, GeoJSON route rendering, and geodetic coordinate validation across `@ec/web` and `@ec/admin`.

It removes dependencies on third-party commercial mapping SDKs (such as Mapbox or Google Maps) by providing direct integration with open vector tiles (OpenFreeMap Positron and Dark) and OSRM routing.

---

## ✨ Features

- 🎨 **Unified Style Catalog**: Pre-configured vector styles including OpenFreeMap Positron (light storefront mode) and Dark (admin dispatch center).
- 📍 **Geographic Validation**: Robust coordinate checking ensuring longitudes `[-180, 180]` and latitudes `[-90, 90]`, plus Cambodia bounding box validations (`isWithinCambodia`).
- 📏 **Geodesic Calculations**: Built-in Haversine distance computations (`calculateDistance`) in kilometers.
- 🛣️ **Route Layer Management**: Helpers to dynamically mount, style, and update GeoJSON route polylines (`addRouteLayer`, `updateRouteSource`).
- 📌 **Custom Marker Factories**: Clean DOM element creation for store fulfillment hubs, live courier GPS pins, and delivery destination markers.
- 🧹 **Lifecycle Safety**: Robust initialization (`createMap`) and teardown (`destroyMap`) utilities to prevent WebGL memory leaks during React component unmounting.

---

## 🛠️ Usage

### 1. Initialization

```typescript
import { createMap, mapStyles } from "@ec/map-basemap";

const map = createMap({
  container: "map-container-id",
  style: mapStyles.positron, // Or mapStyles.dark
  center: [104.9160, 11.5564], // [lng, lat] Phnom Penh
  zoom: 13,
});
```

### 2. Adding a Route Polyline

```typescript
import { addRouteLayer, updateRouteSource } from "@ec/map-basemap";

// Add GeoJSON route line
addRouteLayer(map, {
  sourceId: "delivery-route",
  coordinates: [
    [104.9160, 11.5564],
    [104.9282, 11.5621],
  ],
  color: "#2563eb",
  width: 4,
});

// Update route coordinates dynamically
updateRouteSource(map, "delivery-route", newCoordinates);
```

### 3. Coordinate & Cambodia Validation

```typescript
import { validateCoordinates, isWithinCambodia, calculateDistance } from "@ec/map-basemap";

// Validate [lng, lat]
const isValid = validateCoordinates([104.9160, 11.5564]); // true

// Check Cambodia territorial boundary
const inCambodia = isWithinCambodia(104.9160, 11.5564); // true

// Calculate distance between two coordinates in km
const distanceKm = calculateDistance([104.9160, 11.5564], [104.9282, 11.5621]);
```

---

## 🧪 Testing

```bash
# Run unit test suite (Node test runner)
pnpm --filter @ec/map-basemap test

# Type check
pnpm --filter @ec/map-basemap typecheck
```
