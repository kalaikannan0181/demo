import {
  createRazorpayOrder,
  failOrderPayment,
  verifyRazorpayPayment,
  type ApiOrder,
} from "./commerce";

declare global {
  interface Window {
    Razorpay?: new (options: {
      key: string;
      amount: number;
      currency: string;
      name: string;
      description: string;
      order_id: string;
      prefill?: { name?: string; email?: string; contact?: string };
      theme?: { color?: string };
      handler: (response: {
        razorpay_order_id: string;
        razorpay_payment_id: string;
        razorpay_signature: string;
      }) => void;
      modal?: { ondismiss?: () => void };
    }) => { open: () => void };
  }
}

function loadRazorpayScript(): Promise<boolean> {
  if (typeof window === "undefined") return Promise.resolve(false);
  if (window.Razorpay) return Promise.resolve(true);
  return new Promise((resolve) => {
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.async = true;
    script.onload = () => resolve(Boolean(window.Razorpay));
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

export async function processRazorpayForOrder(params: {
  orderNumber: string;
  customerName: string;
  customerEmail: string;
  customerPhone?: string | null;
}): Promise<ApiOrder> {
  const gateway = await createRazorpayOrder(params.orderNumber);

  if (gateway.mode === "live_api" || gateway.mode === "razorpay") {
    const loaded = await loadRazorpayScript();
    if (!loaded || !window.Razorpay) {
      const reason = "Unable to load Razorpay Standard Checkout script";
      await failOrderPayment(params.orderNumber, reason).catch(() => null);
      throw new Error(reason);
    }

    return new Promise<ApiOrder>((resolve, reject) => {
      const rzp = new window.Razorpay!({
        key: gateway.key_id,
        amount: gateway.amount,
        currency: gateway.currency,
        name: "VAEL Saree Atelier",
        description: `Order #${params.orderNumber}`,
        order_id: gateway.razorpay_order_id,
        prefill: {
          name: params.customerName,
          email: params.customerEmail,
          contact: params.customerPhone || undefined,
        },
        theme: { color: "#8C6B38" },
        handler: async (rsp) => {
          try {
            const verified = await verifyRazorpayPayment(params.orderNumber, {
              provider_order_id: rsp.razorpay_order_id,
              provider_payment_id: rsp.razorpay_payment_id,
              provider_signature: rsp.razorpay_signature,
            });
            resolve(verified);
          } catch (err) {
            const reason = err instanceof Error ? err.message : "Payment verification failed";
            await failOrderPayment(params.orderNumber, reason).catch(() => null);
            reject(err);
          }
        },
        modal: {
          ondismiss: async () => {
            const reason = "Payment cancelled by customer";
            await failOrderPayment(params.orderNumber, reason).catch(() => null);
            reject(new Error(reason));
          },
        },
      });
      rzp.open();
    });
  }

  const isProductionHost =
    import.meta.env.PROD &&
    typeof window !== "undefined" &&
    !["localhost", "127.0.0.1"].includes(window.location.hostname);
  if (isProductionHost) {
    throw new Error("Razorpay live gateway credentials are not configured on the server.");
  }

  // Local development simulation when Razorpay keys are not configured in .env
  try {
    return await verifyRazorpayPayment(params.orderNumber, {
      provider_order_id: gateway.razorpay_order_id,
      provider_payment_id: `pay_test_${params.orderNumber.replace(/[^A-Za-z0-9]/g, "")}`,
    });
  } catch (err) {
    const reason = err instanceof Error ? err.message : "Payment verification failed";
    await failOrderPayment(params.orderNumber, reason).catch(() => null);
    throw err;
  }
}
