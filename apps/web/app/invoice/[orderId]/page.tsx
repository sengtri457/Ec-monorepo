import type { Metadata } from "next";
import InvoiceClient from "@/components/InvoiceClient";
import { NO_INDEX_METADATA } from "@/lib/seo";

export const metadata: Metadata = {
  title: "Order Invoice",
  ...NO_INDEX_METADATA,
};

export default async function InvoicePage({
  params,
  searchParams,
}: {
  params: Promise<{ orderId: string }>;
  searchParams?: Promise<{ token?: string }>;
}) {
  const { orderId } = await params;
  const resolvedSearchParams = searchParams ? await searchParams : undefined;
  const token = resolvedSearchParams?.token;

  return <InvoiceClient orderId={orderId} token={token} />;
}
