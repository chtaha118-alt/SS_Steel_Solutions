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
    return jsonResponse(400, { error: "Invalid request." });
  }
  if (!body || typeof body !== "object") {
    return jsonResponse(400, { error: "Invalid request." });
  }

  const { action, user_id: userId, email } = body as {
    action?: unknown;
    user_id?: unknown;
    email?: unknown;
  };
  if (action !== "delete" || typeof userId !== "string" || !userId) {
    return jsonResponse(400, { error: "Invalid account-removal request." });
  }

  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY");
  const serviceRoleKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (!supabaseUrl || !anonKey || !serviceRoleKey) {
    return jsonResponse(500, { error: "Account-removal service is not configured." });
  }

  const callerClient = createClient(supabaseUrl, anonKey, {
    auth: { autoRefreshToken: false, persistSession: false },
    global: { headers: { Authorization: request.headers.get("Authorization") ?? "" } },
  });
  const { data: callerData, error: callerError } = await callerClient.auth.getUser();
  if (callerError || !callerData.user) {
    return jsonResponse(401, { error: "Your admin session is invalid." });
  }

  const adminClient = createClient(supabaseUrl, serviceRoleKey, {
    auth: { autoRefreshToken: false, persistSession: false },
  });
  const { data: callerProfile, error: profileError } = await adminClient
    .from("profiles")
    .select("role")
    .eq("id", callerData.user.id)
    .maybeSingle();
  if (profileError || callerProfile?.role !== "admin") {
    return jsonResponse(403, { error: "Only administrators can remove accounts." });
  }

  const { data: targetProfile, error: targetError } = await adminClient
    .from("profiles")
    .select("role,email")
    .eq("id", userId)
    .maybeSingle();
  if (targetError) {
    return jsonResponse(500, { error: "Could not verify the target account." });
  }
  if (!targetProfile) {
    return jsonResponse(404, { error: "This account no longer exists." });
  }
  if (targetProfile.role === "admin") {
    return jsonResponse(403, { error: "Administrator accounts cannot be removed." });
  }

  const normalizedEmail = typeof email === "string"
    ? email.trim().toLowerCase()
    : "";
  if (normalizedEmail && targetProfile.email?.toLowerCase() !== normalizedEmail) {
    return jsonResponse(400, { error: "The selected account details changed. Refresh and try again." });
  }

  const { data: customerRows, error: customerLookupError } = await adminClient
    .from("customers")
    .select("id")
    .eq("user_id", userId);
  if (customerLookupError) {
    return jsonResponse(500, { error: "Could not prepare the account for removal." });
  }
  const customerIds = (customerRows ?? []).map((row) => row.id);
  if (customerIds.length > 0) {
    const { error: paymentError } = await adminClient
      .from("payments")
      .delete()
      .in("customer_id", customerIds);
    if (paymentError) {
      return jsonResponse(500, { error: "Could not remove the customer's payment history." });
    }
    const { error: invoiceError } = await adminClient
      .from("invoices")
      .delete()
      .in("customer_id", customerIds);
    if (invoiceError) {
      return jsonResponse(500, { error: "Could not remove the customer's invoices." });
    }
    const { error: orderError } = await adminClient
      .from("orders")
      .delete()
      .in("customer_id", customerIds);
    if (orderError) {
      return jsonResponse(500, { error: "Could not remove the customer's orders." });
    }
    const { error: customerError } = await adminClient
      .from("customers")
      .delete()
      .in("id", customerIds);
    if (customerError) {
      return jsonResponse(500, { error: "Could not remove the customer's profile." });
    }
  }

  const { error: deleteError } = await adminClient.auth.admin.deleteUser(userId);
  if (deleteError) {
    console.error("Registered user deletion failed:", deleteError.message);
    return jsonResponse(500, { error: "Could not remove this account." });
  }
  return jsonResponse(200, { message: "Account removed." });
});
