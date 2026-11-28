export const LABELS: Record<string, string> = {
  VendorName: "発行元",
  VendorAddress: "発行元住所",
  VendorTaxId: "登録番号",
  CustomerName: "宛先",
  CustomerTaxId: "宛先の登録番号",
  InvoiceId: "請求書番号",
  InvoiceDate: "請求日",
  DueDate: "支払期限",
  SubTotal: "小計",
  TotalTax: "税額",
  InvoiceTotal: "合計",
  AmountDue: "請求額",
  PurchaseOrder: "発注番号",
  PaymentTerm: "支払条件",
};

/** Always shown, even when the model returned nothing (shows as 未検出). */
export const EXPECTED = [
  "VendorName", "VendorAddress", "VendorTaxId", "CustomerName", "InvoiceId",
  "InvoiceDate", "DueDate", "SubTotal", "TotalTax", "InvoiceTotal",
];

export type Cols = [key: string, label: string][];

export const ITEM_COLS: Cols = [
  ["Description", "品目"],
  ["Quantity", "数量"],
  ["Unit", "単位"],
  ["UnitPrice", "単価"],
  ["Amount", "金額"],
];

export const TAX_COLS: Cols = [
  ["Description", "内訳"],
  ["Rate", "税率"],
  ["NetAmount", "税抜"],
  ["Amount", "税額"],
];
