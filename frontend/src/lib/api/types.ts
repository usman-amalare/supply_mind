import type { components } from "@/api/schema";

export type AuthResponse = components["schemas"]["AuthResponse"];
export type CsrfResponse = components["schemas"]["CsrfResponse"];
export type LoginRequest = components["schemas"]["LoginRequest"];
export type RegisterRequest = components["schemas"]["RegisterRequest"];
export type UserView = components["schemas"]["UserView"];
export type WorkspaceView = components["schemas"]["WorkspaceView"];
export type WorkspacePatch = components["schemas"]["WorkspacePatch"];
export type WorkspaceSettingsView = components["schemas"]["WorkspaceSettingsView"];
export type WorkspaceSettingsPatch = components["schemas"]["WorkspaceSettingsPatch"];
export type OnboardingStatus = components["schemas"]["OnboardingStatus"];
export type OnboardingStep = components["schemas"]["OnboardingStep"];
export type ProductView = components["schemas"]["ProductView"];
export type ProductCreate = components["schemas"]["ProductCreate"];
export type ProductUpdate = components["schemas"]["ProductUpdate"];
export type VendorView = components["schemas"]["VendorView"];
export type VendorCreate = components["schemas"]["VendorCreate"];
export type VendorUpdate = components["schemas"]["VendorUpdate"];
export type ProductVendorView = components["schemas"]["ProductVendorView"];
export type StockAdjustmentView = components["schemas"]["StockAdjustmentView"];
export type StockAdjustmentCreate = components["schemas"]["StockAdjustmentCreate"];
export type ProductStockSummary = components["schemas"]["ProductStockSummary"];
export type AlertView = components["schemas"]["AlertView"];
export type RiskSnapshotView = components["schemas"]["RiskSnapshotView"];
export type RiskRecalculateResponse = components["schemas"]["RiskRecalculateResponse"];
export type ExplanationGenerateResponse = components["schemas"]["ExplanationGenerateResponse"];
export type ExplanationView = components["schemas"]["ExplanationView"];
export type OrderView = components["schemas"]["OrderView"];
export type OrderCreate = components["schemas"]["OrderCreate"];
export type OrderReceiptRequest = components["schemas"]["OrderReceiptRequest"];
export type SalesImportView = components["schemas"]["SalesImportView"];
export type SalesCoverageView = components["schemas"]["SalesCoverageView"];
export type FxStatusView = components["schemas"]["FxStatusView"];
export type AiUsageView = components["schemas"]["AiUsageView"];
export type AuditLogView = components["schemas"]["AuditLogView"];
export type VendorDeliveryPerformance = components["schemas"]["VendorDeliveryPerformance"];
export type RiskFactor = components["schemas"]["RiskFactor"];
export type ErrorEnvelope = components["schemas"]["ErrorEnvelopeModel"];
export type ErrorBody = components["schemas"]["ErrorBodyModel"];

export type Page<T> = {
  items: T[];
  page: number;
  page_size: number;
  total: number;
};

export type ListParams = {
  page?: number;
  page_size?: number;
  q?: string;
  include_archived?: boolean;
};
