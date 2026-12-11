import {
  Product,
  ProductVariant,
  CartItem,
  Customer,
  Order,
  Audience,
  Department,
  Subcategory,
  ShippingMethod,
  PaymentMethod,
  DeliveryShipment,
} from "@/types";
import { apiClient, API_BASE, getApiBase } from "@/lib/apiClient";
import { getProductImageDimensions } from "@/lib/image-dimensions";
export { API_BASE, getApiBase };

interface DjangoVariantResponse {
  id: number;
  sku: string;
  size?: string;
  color?: string;
  color_hex?: string;
  price: string | number;
  stock: number;
  is_default?: boolean;
  is_active?: boolean;
}

interface DjangoTimelineEventResponse {
  id: number;
  status: string;
  title: string;
  description: string;
  location: string;
  occurred_at: string;
}

interface DjangoProductResponse {
  id: number;
  slug: string;
  title: string;
  description?: string;
  price: string | number;
  thumbnail: string;
  category?: { name: string; slug: string } | string;
  category_name?: string;
  department?: string;
  audience?: string;
  subcategory?: string;
  fabric?: string;
  total_stock?: number;
  stock?: number;
  variants?: DjangoVariantResponse[];
  images?: { id: number; image_url: string; alt_text?: string; is_primary?: boolean }[];
  updated_at?: string;
}

export function transformDjangoProduct(item: DjangoProductResponse): Product {
  const variants: ProductVariant[] = (item.variants || []).map((v) => ({
    id: v.id,
    productId: item.id,
    sku: v.sku,
    size: v.size,
    color: v.color,
    colorHex: v.color_hex,
    price: typeof v.price === "string" ? parseFloat(v.price) : v.price,
    stock: v.stock,
    isDefault: v.is_default,
    thumbnail: item.thumbnail,
  }));

  const sizes = Array.from(new Set(variants.map((v) => v.size).filter((s): s is string => Boolean(s))));
  const categoryName =
    typeof item.category === "object"
      ? item.category.name
      : item.category_name || item.category || "Clothes";

  const images = (item.images || [])
    .filter((img) => Boolean(img.image_url))
    .map((img) => ({
      id: img.id,
      imageUrl: img.image_url,
      altText: img.alt_text,
      isPrimary: img.is_primary,
    }));

  const dims = getProductImageDimensions(item.thumbnail);

  return {
    id: item.id,
    slug: item.slug,
    title: item.title,
    description: item.description || "",
    price: typeof item.price === "string" ? parseFloat(item.price) : item.price,
    stock: item.total_stock ?? item.stock ?? 20,
    thumbnail: item.thumbnail,
    imageWidth: dims.width,
    imageHeight: dims.height,
    category: categoryName,
    department: item.department as Department | undefined,
    audience: item.audience as Audience | undefined,
    subcategory: item.subcategory as Subcategory | undefined,
    fabric: item.fabric,
    sizes: sizes.length > 0 ? sizes : undefined,
    variants: variants.length > 0 ? variants : undefined,
    images: images.length > 0 ? images : undefined,
    updatedAt: item.updated_at,
  };
}

/**
 * Fetch all catalog products strictly from the backend Django microservice.
 * Follows DRF pagination links so sitemap and catalog receive every product.
 */
export async function fetchCatalogProducts(params?: {
  department?: string;
  audience?: string;
  category?: string;
  subcategory?: string;
  search?: string;
  sort?: string;
}): Promise<Product[]> {
  try {
    const query = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, val]) => {
        if (val && val !== "all") query.set(key, val);
      });
    }

    const baseCatalogUrl = `${getApiBase()}/catalog/products/`;
    const qs = query.toString();
    let nextUrl: string | null = qs ? `${baseCatalogUrl}?${qs}` : baseCatalogUrl;
    const allResults: DjangoProductResponse[] = [];
    const MAX_PAGES = 20;

    for (let page = 0; page < MAX_PAGES && nextUrl; page++) {
      const currentUrl: string = nextUrl;
      const res: Response = await fetch(currentUrl, {
        headers: { Accept: "application/json" },
        next: { revalidate: 60 },
      });

      if (!res.ok) {
        throw new Error(`Backend responded with HTTP ${res.status}`);
      }

      const data = (await res.json()) as {
        next?: string | null;
        results?: DjangoProductResponse[];
      } | DjangoProductResponse[];
      const pageResults: DjangoProductResponse[] = Array.isArray(data)
        ? data
        : data.results || [];
      allResults.push(...pageResults);

      const rawNext = !Array.isArray(data) ? data.next : null;
      if (typeof rawNext === "string" && rawNext.trim()) {
        try {
          const parsedNext = new URL(rawNext, baseCatalogUrl);
          nextUrl = `${baseCatalogUrl}${parsedNext.search}`;
        } catch {
          nextUrl = null;
        }
      } else {
        nextUrl = null;
      }
    }

    return allResults.map(transformDjangoProduct);
  } catch (error) {
    console.error("Failed to fetch catalog from backend microservice:", error);
    return [];
  }
}

/**
 * Fetch a single product detail strictly from backend microservice.
 */
export async function fetchProductDetail(slugOrId: string | number): Promise<Product | null> {
  try {
    const res = await fetch(`${getApiBase()}/catalog/products/${slugOrId}/`, {
      headers: { Accept: "application/json" },
      next: { revalidate: 60 },
    });

    if (!res.ok) {
      console.warn(`Product not found on backend (HTTP ${res.status})`);
      return null;
    }

    const data: DjangoProductResponse = await res.json();
    return transformDjangoProduct(data);
  } catch (error) {
    console.error(`Failed to fetch product "${slugOrId}" from backend:`, error);
    return null;
  }
}

/**
 * Fetch live shipping methods strictly from Order Service database.
 */
export async function fetchShippingMethods(): Promise<Record<string, unknown>[]> {
  try {
    const res = await fetch(`${getApiBase()}/orders/shipping-methods/`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    if (!res.ok) return [];
    return await res.json();
  } catch (err) {
    console.error("Failed to fetch shipping methods from backend:", err);
    return [];
  }
}

/**
 * Fetch live categories strictly from Product Service database.
 */
export async function fetchCategories(): Promise<Record<string, unknown>[]> {
  try {
    const res = await fetch(`${getApiBase()}/catalog/categories/`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    if (!res.ok) return [];
    return await res.json();
  } catch (err) {
    console.error("Failed to fetch categories from backend:", err);
    return [];
  }
}

export interface CheckoutApiResponse {
  order: {
    id: string;
    order_number: string;
    customer_name: string;
    customer_email: string;
    customer_phone: string;
    customer_telegram?: string;
    city_province: string;
    khan_district?: string;
    sangkat_commune?: string;
    street_address: string;
    landmark?: string;
    subtotal: string | number;
    shipping_cost: string | number;
    tax: string | number;
    total_usd: string | number;
    total_khr: number;
    status: string;
    payment_status: string;
    guest_access_token?: string;
    tracking_number?: string;
    created_at: string;
  };
  payment?: {
    id: string;
    method?: string;
    payment_method?: string;
    status: "PENDING" | "COMPLETED" | "FAILED" | "EXPIRED" | "REFUNDED" | string;
    amount_usd: string;
    amount_khr: number;
    khqr_payload: string;
    khqr_md5: string;
    merchant_name?: string;
    expires_at?: string;
    is_expired?: boolean;
    provider_reference?: string;
  };
}

/**
 * Submit checkout order to Django backend with atomic stock deduction and KHQR payload generation.
 */
export async function submitOrderCheckout(payload: {
  customer: Customer;
  items: CartItem[];
  token?: string | null;
}): Promise<CheckoutApiResponse> {
  const backendItems = payload.items.map((item) => {
    const variantId = item.variantId || item.productId;
    return {
      variant_id: variantId,
      quantity: item.quantity,
      product_title: item.title,
      product_thumbnail: item.thumbnail || "",
      sku: item.sku || `SKU-${variantId}`,
      size: item.selectedSize || "",
      color: item.selectedColor || "",
      unit_price: Number(item.price.toFixed(2)),
    };
  });

  const bodyData = {
    name: payload.customer.name,
    email: payload.customer.email,
    phone: payload.customer.phone,
    telegram: payload.customer.telegram || "",
    city_province: payload.customer.cityProvince,
    khan_district: payload.customer.khanDistrict || "",
    sangkat_commune: payload.customer.sangkatCommune || "",
    street_address: payload.customer.streetAddress,
    landmark: payload.customer.landmark || "",
    shipping_method: payload.customer.shippingMethod || "phnom_penh_express",
    payment_method: (payload.customer.paymentMethod || "khqr").toUpperCase(),
    order_notes: payload.customer.orderNotes || "",
    items: backendItems,
  };

  const backendData = await apiClient<{
    order: CheckoutApiResponse["order"] & { guest_access_token?: string };
    guest_access_token?: string;
    message?: string;
  }>("/orders/checkout/", {
    method: "POST",
    body: JSON.stringify(bodyData),
  });

  const order = backendData.order;
  if (!order.guest_access_token && backendData.guest_access_token) {
    order.guest_access_token = backendData.guest_access_token;
  }

  const paymentMethodUpper = (payload.customer.paymentMethod || "khqr").toUpperCase();
  let paymentRecord = undefined;
  try {
    paymentRecord = await apiClient<CheckoutApiResponse["payment"]>("/payments/", {
      method: "POST",
      headers: order.guest_access_token
        ? { "X-Order-Token": order.guest_access_token }
        : undefined,
      body: JSON.stringify({
        order_id: order.id,
        order_number: order.order_number,
        payment_method: paymentMethodUpper,
        amount_usd: typeof order.total_usd === "string" ? order.total_usd : Number(order.total_usd).toFixed(2),
        amount_khr: order.total_khr || Math.round(Number(order.total_usd) * 4100),
      }),
    });
  } catch (payErr) {
    if (paymentMethodUpper === "KHQR") {
      const detail = payErr instanceof Error ? payErr.message : "Payment service unavailable.";
      throw new Error(`Unable to initialize Bakong KHQR payment: ${detail}`);
    }
    console.warn("Error creating payment record in payment-service:", payErr);
  }

  return {
    order,
    payment: paymentRecord,
  };
}

export async function checkPaymentStatus(
  paymentId: string,
  orderToken?: string
): Promise<{
  id?: string;
  payment_id?: string;
  order_number: string;
  status: "PENDING" | "COMPLETED" | "FAILED" | "EXPIRED" | "REFUNDED";
  amount_usd: string;
  amount_khr: number;
  khqr_payload?: string;
  khqr_md5?: string;
  merchant_name?: string;
  expires_at?: string;
  is_expired?: boolean;
  provider_reference?: string;
  paid_at?: string;
  verification_state?: "ok" | "provider_auth_error" | "provider_rate_limited" | "provider_unavailable" | "order_sync_error" | "demo_mode";
  verification_message?: string;
}> {
  return apiClient(`/payments/${paymentId}/status/`, {
    cache: "no-store",
    headers: orderToken ? { "X-Order-Token": orderToken } : undefined,
  });
}

export async function refreshKhqrPayment(
  paymentId: string,
  orderToken?: string
): Promise<{
  id: string;
  order_number: string;
  status: "PENDING" | "COMPLETED" | "FAILED" | "EXPIRED" | "REFUNDED";
  amount_usd: string;
  amount_khr: number;
  khqr_payload: string;
  khqr_md5: string;
  expires_at?: string;
  is_expired?: boolean;
}> {
  return apiClient(`/payments/${paymentId}/refresh/`, {
    method: "POST",
    cache: "no-store",
    headers: orderToken ? { "X-Order-Token": orderToken } : undefined,
  });
}

/**
 * Trigger immediate verification of payment.
 */
export async function verifyPayment(
  paymentId: string,
  orderToken?: string
): Promise<Record<string, unknown>> {
  return apiClient(`/payments/${paymentId}/verify/`, {
    method: "POST",
    headers: orderToken ? { "X-Order-Token": orderToken } : undefined,
    body: JSON.stringify({ status: "PAID" }),
  });
}

interface DjangoOrderResponse {
  id?: string;
  order_number: string;
  created_at: string;
  customer_name: string;
  customer_email: string;
  customer_phone: string;
  customer_telegram?: string;
  street_address: string;
  khan_district?: string;
  city_province: string;
  sangkat_commune?: string;
  landmark?: string;
  shipping_method?: { code?: string };
  shipping_cost: string;
  payments?: Array<{ payment_method?: string }>;
  order_notes?: string;
  subtotal: string;
  tax?: string;
  total_usd: string;
  total_khr?: number;
  tracking_number?: string;
  guest_access_token?: string;
  status: string;
  payment_status?: string;
  payment_method?: string;
  items?: Array<{
    sku?: string;
    variant?: { product_id?: number; id?: number };
    size?: string;
    color?: string;
    product_title?: string;
    product_thumbnail?: string;
    unit_price: string;
    quantity: number;
  }>;
}

export async function fetchOrCreateOrderPayment(
  orderId: string,
  orderNumber: string,
  amountUsd: number,
  amountKhr?: number,
  orderToken?: string
): Promise<{
  id: string;
  khqr_payload: string;
  expires_at?: string;
  amount_usd: string | number;
  amount_khr: number;
}> {
  const headers = orderToken ? { "X-Order-Token": orderToken } : undefined;
  try {
    return await apiClient(`/payments/order/${orderId}/`, {
      headers,
      cache: "no-store",
    });
  } catch {
    return apiClient(`/payments/`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        order_id: orderId,
        order_number: orderNumber,
        payment_method: "KHQR",
        amount_usd: amountUsd.toFixed(2),
        amount_khr: amountKhr || Math.round(amountUsd * 4100),
      }),
    });
  }
}

/**
 * Fetch official verified order receipt by order number with owner/token validation.
 */
export async function fetchOrderDetail(
  orderNumber: string,
  token?: string
): Promise<Order | null> {
  try {
    let orderToken = token;
    if (!orderToken && typeof window !== "undefined") {
      const sp = new URLSearchParams(window.location.search);
      orderToken =
        sp.get("token") ||
        window.sessionStorage.getItem(`order_token:${orderNumber}`) ||
        undefined;
    }

    const data = await apiClient<DjangoOrderResponse>(`/orders/${orderNumber}/`, {
      params: orderToken ? { token: orderToken } : undefined,
      headers: orderToken ? { "X-Order-Token": orderToken } : undefined,
      cache: "no-store",
    });

    let detectedPaymentMethod: PaymentMethod =
      (data.payment_method?.toLowerCase() as PaymentMethod) ||
      (data.payments?.[0]?.payment_method?.toLowerCase() as PaymentMethod) ||
      (data.payment_status === "UNPAID" ? "cod" : ("khqr" as PaymentMethod));

    const paymentOrderToken = orderToken || data.guest_access_token;
    if (data.id && !data.payment_method) {
      try {
        const payRes = await apiClient<{ payment_method?: string }>(`/payments/order/${data.id}/`, {
          headers: paymentOrderToken ? { "X-Order-Token": paymentOrderToken } : undefined,
          cache: "no-store",
        });
        if (payRes?.payment_method) {
          detectedPaymentMethod = payRes.payment_method.toLowerCase() as PaymentMethod;
        }
      } catch {
        // Fall back gracefully
      }
    }

    return {
      id: data.order_number,
      backendId: data.id,
      guestAccessToken: data.guest_access_token,
      createdAt: data.created_at,
      customer: {
        name: data.customer_name,
        email: data.customer_email,
        phone: data.customer_phone,
        telegram: data.customer_telegram,
        address: `${data.street_address}, ${data.khan_district ? data.khan_district + ", " : ""}${data.city_province}`,
        cityProvince: data.city_province,
        khanDistrict: data.khan_district,
        sangkatCommune: data.sangkat_commune,
        streetAddress: data.street_address,
        landmark: data.landmark,
        shippingMethod: (data.shipping_method?.code as ShippingMethod) || "phnom_penh_express",
        shippingCost: parseFloat(data.shipping_cost || "0"),
        paymentMethod: detectedPaymentMethod,
        orderNotes: data.order_notes,
      },
      items: (data.items || []).map((item) => ({
        id: `${item.sku}`,
        productId: item.variant?.product_id || 1,
        variantId: item.variant?.id,
        sku: item.sku,
        selectedSize: item.size,
        selectedColor: item.color,
        title: item.product_title || "Apparel Item",
        price: parseFloat(item.unit_price),
        thumbnail: item.product_thumbnail || "/collection/ctrl-blazer.webp",
        quantity: item.quantity,
      })),
      subtotal: parseFloat(data.subtotal),
      shippingCost: parseFloat(data.shipping_cost),
      tax: parseFloat(data.tax || "0"),
      total: parseFloat(data.total_usd),
      totalKhr: data.total_khr,
      trackingNumber: data.tracking_number,
      status: (data.status?.toLowerCase() as Order["status"]) || "confirmed",
      paymentStatus: data.payment_status || "PENDING",
    };
  } catch (err) {
    console.warn(`Could not fetch order ${orderNumber} from backend:`, err);
    return null;
  }
}

export async function fetchDeliveryTracking(
  trackingNumber: string,
  riderToken?: string
): Promise<DeliveryShipment | null> {
  try {
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (riderToken) {
      headers["X-Rider-Token"] = riderToken;
    }
    const qs = riderToken ? `?token=${encodeURIComponent(riderToken)}` : "";
    const res = await fetch(
      `${getApiBase()}/orders/tracking/${encodeURIComponent(trackingNumber)}/${qs}`,
      {
        cache: "no-store",
        headers,
      }
    );
    if (!res.ok) {
      return null;
    }
    const data = await res.json();
    return {
      id: data.id,
      orderNumber: data.order_number,
      trackingNumber: data.tracking_number,
      courierName: data.courier_name,
      courierPhone: data.courier_phone,
      driverName: data.driver_name,
      driverPhone: data.driver_phone,
      vehicleInfo: data.vehicle_info,
      status: data.status,
      shippingMethodCode: data.shipping_method_code,
      destinationCity: data.destination_city,
      destinationAddress: data.destination_address,
      recipientName: data.recipient_name,
      recipientPhone: data.recipient_phone,
      originLat: parseFloat(data.origin_lat || "11.5761"),
      originLng: parseFloat(data.origin_lng || "104.8988"),
      destLat: parseFloat(data.dest_lat || "11.5564"),
      destLng: parseFloat(data.dest_lng || "104.9282"),
      currentLat: data.current_lat ? parseFloat(data.current_lat) : undefined,
      currentLng: data.current_lng ? parseFloat(data.current_lng) : undefined,
      heading: data.heading,
      speed: data.speed,
      estimatedDeliveryAt: data.estimated_delivery_at,
      dispatchedAt: data.dispatched_at,
      deliveredAt: data.delivered_at,
      deliveryOtp: data.delivery_otp,
      proofPhotoUrl: data.proof_photo_url,
      failureReason: data.failure_reason,
      timeline: (data.timeline || []).map((ev: DjangoTimelineEventResponse) => ({
        id: ev.id,
        status: ev.status,
        title: ev.title,
        description: ev.description,
        location: ev.location,
        occurred_at: ev.occurred_at,
      })),
      createdAt: data.created_at,
      updatedAt: data.updated_at,
    };
  } catch (err) {
    console.warn("Could not fetch delivery tracking:", err);
    return null;
  }
}

export async function updateRiderLocation(
  trackingNumber: string,
  coords: { latitude: number; longitude: number; heading?: number | null; speed?: number | null },
  riderToken?: string
): Promise<boolean> {
  try {
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (riderToken) {
      headers["X-Rider-Token"] = riderToken;
    }
    const res = await fetch(
      `${getApiBase()}/orders/tracking/${encodeURIComponent(trackingNumber)}/location/`,
      {
        method: "PATCH",
        headers,
        body: JSON.stringify(coords),
      }
    );
    return res.ok;
  } catch {
    return false;
  }
}

export async function updateRiderStatus(
  trackingNumber: string,
  payload: {
    status: "PICKED_UP" | "OUT_FOR_DELIVERY" | "DELIVERED" | "FAILED_ATTEMPT";
    delivery_otp?: string;
    proof_photo_url?: string;
    failure_reason?: string;
    notes?: string;
  },
  riderToken?: string
): Promise<{ ok: boolean; error?: string; shipment?: DeliveryShipment }> {
  try {
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (riderToken) {
      headers["X-Rider-Token"] = riderToken;
    }
    const res = await fetch(
      `${getApiBase()}/orders/tracking/${encodeURIComponent(trackingNumber)}/status/`,
      {
        method: "PATCH",
        headers,
        body: JSON.stringify(payload),
      }
    );
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      return {
        ok: false,
        error: data?.error?.message || data?.detail || "Unable to update delivery status.",
      };
    }
    return {
      ok: true,
      shipment: data
        ? {
            id: data.id,
            orderNumber: data.order_number,
            trackingNumber: data.tracking_number,
            courierName: data.courier_name,
            courierPhone: data.courier_phone,
            driverName: data.driver_name,
            driverPhone: data.driver_phone,
            vehicleInfo: data.vehicle_info,
            status: data.status,
            shippingMethodCode: data.shipping_method_code,
            destinationCity: data.destination_city,
            destinationAddress: data.destination_address,
            recipientName: data.recipient_name,
            recipientPhone: data.recipient_phone,
            originLat: parseFloat(data.origin_lat || "11.5761"),
            originLng: parseFloat(data.origin_lng || "104.8988"),
            destLat: parseFloat(data.dest_lat || "11.5564"),
            destLng: parseFloat(data.dest_lng || "104.9282"),
            currentLat: data.current_lat ? parseFloat(data.current_lat) : undefined,
            currentLng: data.current_lng ? parseFloat(data.current_lng) : undefined,
            heading: data.heading,
            speed: data.speed,
            estimatedDeliveryAt: data.estimated_delivery_at,
            dispatchedAt: data.dispatched_at,
            deliveredAt: data.delivered_at,
            deliveryOtp: data.delivery_otp,
            proofPhotoUrl: data.proof_photo_url,
            failureReason: data.failure_reason,
            timeline: (data.timeline || []).map((ev: DjangoTimelineEventResponse) => ({
              id: ev.id,
              status: ev.status,
              title: ev.title,
              description: ev.description,
              location: ev.location,
              occurred_at: ev.occurred_at,
            })),
            createdAt: data.created_at,
            updatedAt: data.updated_at,
          }
        : undefined,
    };
  } catch {
    return { ok: false, error: "Network error communicating with order service." };
  }
}

interface PaginatedListResponse<T> {
  results?: T[];
}

export async function fetchCustomerOrders(): Promise<Order[]> {
  try {
    const res = await apiClient<DjangoOrderResponse[] | PaginatedListResponse<DjangoOrderResponse>>("/orders/", {
      cache: "no-store",
    });
    const orderList = Array.isArray(res) ? res : res.results || [];
    return orderList.map((data: DjangoOrderResponse) => ({
      id: data.order_number,
      backendId: data.id,
      guestAccessToken: data.guest_access_token,
      createdAt: data.created_at,
      customer: {
        name: data.customer_name || "",
        email: data.customer_email || "",
        phone: data.customer_phone || "",
        telegram: data.customer_telegram,
        address: `${data.street_address || ""}, ${data.khan_district ? data.khan_district + ", " : ""}${data.city_province || ""}`,
        cityProvince: data.city_province || "",
        khanDistrict: data.khan_district,
        sangkatCommune: data.sangkat_commune,
        streetAddress: data.street_address || "",
        landmark: data.landmark,
        shippingMethod: (data.shipping_method?.code as ShippingMethod) || "phnom_penh_express",
        shippingCost: parseFloat(String(data.shipping_cost || "0")),
        paymentMethod:
          (data.payment_method?.toLowerCase() as PaymentMethod) ||
          (data.payments?.[0]?.payment_method?.toLowerCase() as PaymentMethod) ||
          (data.payment_status === "UNPAID" ? "cod" : ("khqr" as PaymentMethod)),
        orderNotes: data.order_notes,
      },
      items: (data.items || []).map((item) => ({
        id: `${item.sku || ""}`,
        productId: item.variant?.product_id || 1,
        variantId: item.variant?.id,
        sku: item.sku || "",
        selectedSize: item.size,
        selectedColor: item.color,
        title: item.product_title || "Apparel Item",
        price: parseFloat(String(item.unit_price || "0")),
        thumbnail: item.product_thumbnail || "/collection/ctrl-blazer.webp",
        quantity: item.quantity,
      })),
      subtotal: parseFloat(String(data.subtotal || "0")),
      shippingCost: parseFloat(String(data.shipping_cost || "0")),
      tax: parseFloat(String(data.tax || "0")),
      total: parseFloat(String(data.total_usd || "0")),
      totalKhr: data.total_khr,
      trackingNumber: data.tracking_number,
      status: (data.status?.toLowerCase() as Order["status"]) || "confirmed",
      paymentStatus: data.payment_status || "PENDING",
    }));
  } catch (err) {
    console.warn("Could not fetch customer orders from backend:", err);
    return [];
  }
}

export interface BackendCustomerAddress {
  id: number;
  full_name: string;
  phone: string;
  telegram?: string;
  city_province: string;
  khan_district?: string;
  sangkat_commune?: string;
  street_address: string;
  landmark?: string;
  is_default: boolean;
  created_at?: string;
  updated_at?: string;
}

export async function fetchCustomerAddresses(): Promise<BackendCustomerAddress[]> {
  try {
    const res = await apiClient<BackendCustomerAddress[] | PaginatedListResponse<BackendCustomerAddress>>("/addresses/", {
      cache: "no-store",
    });
    return Array.isArray(res) ? res : res.results || [];
  } catch (err) {
    console.warn("Could not fetch customer addresses from backend:", err);
    return [];
  }
}

export async function createCustomerAddress(payload: {
  full_name: string;
  phone: string;
  telegram?: string;
  city_province: string;
  khan_district?: string;
  sangkat_commune?: string;
  street_address: string;
  landmark?: string;
  is_default?: boolean;
}): Promise<BackendCustomerAddress> {
  return apiClient<BackendCustomerAddress>("/addresses/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateCustomerAddress(
  id: number,
  payload: Partial<BackendCustomerAddress>
): Promise<BackendCustomerAddress> {
  return apiClient<BackendCustomerAddress>(`/addresses/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteCustomerAddress(id: number): Promise<boolean> {
  try {
    await apiClient(`/addresses/${id}/`, {
      method: "DELETE",
    });
    return true;
  } catch {
    return false;
  }
}

export async function changePassword(payload: {
  current_password: string;
  new_password: string;
}): Promise<{ message: string }> {
  return apiClient<{ message: string }>("/auth/password/change/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function requestPasswordReset(email: string): Promise<{ message: string }> {
  return apiClient<{ message: string }>("/auth/password/reset-request/", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function confirmPasswordReset(payload: {
  token: string;
  new_password: string;
}): Promise<{ message: string }> {
  return apiClient<{ message: string }>("/auth/password/reset-confirm/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function cancelCustomerOrder(
  orderNumber: string,
  reason = "",
  orderToken?: string
): Promise<{ ok: boolean; error?: string }> {
  const token =
    orderToken ||
    (typeof window !== "undefined"
      ? window.sessionStorage.getItem(`order_token:${orderNumber}`) || undefined
      : undefined);
  await apiClient(`/orders/${encodeURIComponent(orderNumber)}/cancel/`, {
    method: "POST",
    params: token ? { token } : undefined,
    headers: token ? { "X-Order-Token": token } : undefined,
    body: JSON.stringify({ reason }),
  });
  return { ok: true };
}

export async function requestOrderReturn(
  orderNumber: string,
  reason: string,
  orderToken?: string
): Promise<{ ok: boolean; id?: string; status?: string }> {
  const token =
    orderToken ||
    (typeof window !== "undefined"
      ? window.sessionStorage.getItem(`order_token:${orderNumber}`) || undefined
      : undefined);
  const res = await apiClient<{ id: string; status: string }>(
    `/orders/${encodeURIComponent(orderNumber)}/returns/`,
    {
      method: "POST",
      params: token ? { token } : undefined,
      headers: token ? { "X-Order-Token": token } : undefined,
      body: JSON.stringify({ reason }),
    }
  );
  return { ok: true, id: res.id, status: res.status };
}

export interface ServerCartItemPayload {
  id?: number;
  variant_id: number;
  product_title?: string;
  sku?: string;
  size?: string;
  color?: string;
  unit_price?: number | string;
  quantity: number;
  is_selected?: boolean;
}

export async function fetchServerCart(): Promise<ServerCartItemPayload[]> {
  try {
    const res = await apiClient<{ items?: ServerCartItemPayload[] }>("/cart/", {
      cache: "no-store",
    });
    return res?.items || [];
  } catch {
    return [];
  }
}

export async function syncServerCartItem(
  item: ServerCartItemPayload
): Promise<ServerCartItemPayload[]> {
  try {
    const res = await apiClient<{ items?: ServerCartItemPayload[] }>("/cart/items/", {
      method: "POST",
      body: JSON.stringify(item),
    });
    return res?.items || [];
  } catch {
    return [];
  }
}

export async function updateServerCartItem(
  itemId: number,
  patch: { quantity?: number; is_selected?: boolean }
): Promise<ServerCartItemPayload[]> {
  try {
    const res = await apiClient<{ items?: ServerCartItemPayload[] }>(`/cart/items/${itemId}/`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
    return res?.items || [];
  } catch {
    return [];
  }
}

export async function removeServerCartItem(itemId: number): Promise<void> {
  try {
    await apiClient(`/cart/items/${itemId}/`, {
      method: "DELETE",
    });
  } catch {
    // Preserve optimistic local cart state
  }
}

export default fetchDeliveryTracking;

