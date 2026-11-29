import createClient from "openapi-fetch";
import type { paths } from "./schema";

export const client = createClient<paths>({ baseUrl: window.location.origin });

export const accountDeletion = { pending: false };

client.use({
  onResponse({ request, response }) {
    const isIdentityCall =
      request.url.endsWith("/api/v1/auth/login") || request.url.endsWith("/api/v1/users/me");
    if (response.status === 401 && !isIdentityCall && !accountDeletion.pending) {
      window.location.assign("/login?session=ended");
    }
    return response;
  },
});
