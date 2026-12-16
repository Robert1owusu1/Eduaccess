import "server-only";
import { createClient } from "@supabase/supabase-js";
import { env } from "./server";

/**
 * Service-role client. Bypasses RLS, so it is used for exactly two things:
 * creating learner auth accounts and resetting their PINs. Every caller must
 * first prove, with the teacher's own client, that the teacher owns the class.
 */
export function createAdminClient() {
  return createClient(env("NEXT_PUBLIC_SUPABASE_URL"), env("SUPABASE_SERVICE_KEY"), {
    auth: { persistSession: false, autoRefreshToken: false },
  });
}
