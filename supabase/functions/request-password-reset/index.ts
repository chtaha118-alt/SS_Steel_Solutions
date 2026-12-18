import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

function jsonResponse(status: number, body: Record<string, string>) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });
}

Deno.serve(async (request: Request) => {
  if (request.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }
  if (request.method !== "POST") {
    return jsonResponse(405, { error: "Method not allowed." });
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return jsonResponse(400, { error: "Enter a valid email address." });
  }
  if (!body || typeof body !== "object" || !("email" in body)) {
    return jsonResponse(400, { error: "Enter a valid email address." });
  }

  const rawEmail = (body as { email?: unknown }).email;
  const email = typeof rawEmail === "string" ? rawEmail.trim().toLowerCase() : "";
  if (!email || !email.includes("@")) {
    return jsonResponse(400, { error: "Enter a valid email address." });
  }

  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY");
  const serviceRoleKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (!supabaseUrl || !anonKey || !serviceRoleKey) {
    console.error("Password reset function is missing Supabase configuration.");
    return jsonResponse(500, { error: "Password reset service is not configured." });
  }

  const adminClient = createClient(supabaseUrl, serviceRoleKey, {
    auth: { autoRefreshToken: false, persistSession: false },
  });
  const { data: eligible, error: roleError } = await adminClient.rpc(
    "is_customer_password_reset_allowed",
    { p_email: email },
  );
  if (roleError) {
    console.error("Password reset role lookup failed:", roleError.message);
    return jsonResponse(500, {
      error: "Customer password reset is not configured. Apply database/step9_customer_only_password_reset.sql in the Supabase SQL Editor.",
    });
  }

  if (eligible === true) {
    const authClient = createClient(supabaseUrl, anonKey, {
      auth: { autoRefreshToken: false, persistSession: false },
    });
    const { error: sendError } = await authClient.auth.resetPasswordForEmail(email);
    if (sendError) {
      console.error("Password reset email could not be sent:", sendError.message);
      return jsonResponse(502, { error: "Could not send password reset code." });
    }
  }

  return jsonResponse(200, {
    message: "If an eligible account exists for this email, a reset code has been sent.",
  });
});
