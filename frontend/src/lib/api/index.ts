export { apiRequest, setFetchImplForTests } from "./client";
export type { ApiRequestOptions, HttpMethod } from "./client";
export { getApiBaseUrl, CSRF_HEADER_NAME } from "./config";
export {
  ApiError,
  isErrorEnvelope,
  parseRetryAfter,
  isUnauthenticatedError,
  isCsrfError,
  isWorkspaceUnavailableError,
  formatApiErrorMessage,
} from "./errors";
export { getCsrfToken, setCsrfToken, clearCsrfToken } from "./csrf";
export { register, login, logout, getCurrentUser, refreshCsrf } from "./auth";
export {
  getWorkspace,
  updateWorkspace,
  getWorkspaceSettings,
  updateWorkspaceSettings,
  requestRecipientVerification,
  confirmRecipientVerification,
} from "./workspace";
export { getOnboardingStatus, advanceOnboarding } from "./onboarding";
export {
  listProducts,
  getProduct,
  createProduct,
  updateProduct,
  archiveProduct,
  listProductVendors,
  setProductVendor,
  clearProductVendor,
} from "./products";
export {
  listVendors,
  getVendor,
  createVendor,
  updateVendor,
  archiveVendor,
  getVendorDeliveryPerformance,
} from "./vendors";
export { getStockSummary, listStockAdjustments, createStockAdjustment } from "./stock";
export {
  listRiskSnapshots,
  getProductRisk,
  listProductRiskHistory,
  recalculateProductRisk,
} from "./risk";
export { listAlerts, getAlert, acknowledgeAlert, resolveAlert } from "./alerts";
export {
  listOrders,
  getOrder,
  createOrder,
  createReceipt,
  cancelOrder,
} from "./orders";
export {
  uploadSalesImport,
  listSalesImports,
  getSalesImport,
  commitSalesImport,
  getSalesCoverage,
} from "./sales";
export {
  getProductExplanation,
  generateProductExplanation,
  generateSnapshotExplanation,
} from "./explanations";
export { getFxStatus, refreshFx } from "./fx";
export { listAuditLogs, getAiUsage } from "./audit";
export {
  bootstrapSession,
  clearClientSession,
  applyAuthResponse,
  endSession,
} from "./session";
export type { SessionSnapshot } from "./session";
export {
  getPlatformAdminMe,
  refreshPlatformCsrf,
  platformAdminLogout,
  getPlatformOverview,
  listPlatformWorkspaces,
  getPlatformWorkspace,
  suspendPlatformWorkspace,
  reactivatePlatformWorkspace,
  listPlatformUsers,
  getPlatformUser,
  suspendPlatformUser,
  reactivatePlatformUser,
  revokePlatformUserSessions,
  listPlatformAiUsage,
  getPlatformJobsSummary,
  getPlatformHealth,
  listPlatformAuditLogs,
  getPlatformSettings,
} from "./platformAdmin";
export type {
  PlatformAdminMe,
  PlatformOverview,
  PlatformWorkspaceListItem,
  PlatformWorkspaceDetail,
  PlatformUserListItem,
  PlatformUserDetail,
  PlatformAiUsageRow,
  PlatformJobSummary,
  PlatformHealth,
  PlatformAuditItem,
  PlatformSettingsView,
} from "./platformAdmin";
export type * from "./types";
