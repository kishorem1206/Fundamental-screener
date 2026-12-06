// The app's API calls, split by area. Import { api } from "../api" as before: it holds every call.
import { marketsApi } from "./markets";
import { platformApi } from "./platform";
import { bieApi } from "./bie";
import { analysesApi } from "./analyses";
import { companyApi } from "./company";
import { screensApi } from "./screens";
import { portfolioApi } from "./portfolio";
export type { BrokerConnection, Connections, TradebookSummary } from "./portfolio";

export const api = {
  ...marketsApi,
  ...platformApi,
  ...bieApi,
  ...analysesApi,
  ...companyApi,
  ...screensApi,
  ...portfolioApi,
};
