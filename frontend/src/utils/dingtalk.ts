export function isDingTalkEnv(): boolean {
  const ua = window.navigator.userAgent.toLowerCase();
  const inDingTalk = ua.includes("dingtalk");
  console.log("[DingTalk] userAgent:", ua);
  console.log("[DingTalk] isDingTalkEnv:", inDingTalk);
  return inDingTalk;
}

export async function getAuthCode(corpId: string): Promise<string> {
  console.log("[DingTalk] requestAuthCode corpId:", corpId);
  return new Promise<string>((resolve, reject) => {
    const dd = (window as any).dd;
    if (!dd) {
      console.error("[DingTalk] JS SDK (dd) not found on window");
      reject(new Error("DingTalk JS SDK not found"));
      return;
    }

    dd.ready(() => {
      dd.runtime.permission.requestAuthCode({
        corpId,
        onSuccess: (res: { code: string }) => {
          console.log("[DingTalk] requestAuthCode success, code exists:", !!res.code);
          resolve(res.code);
        },
        onFail: (err: unknown) => {
          console.error("[DingTalk] requestAuthCode failed:", err);
          reject(err instanceof Error ? err : new Error(String(err)));
        }
      });
    });

    dd.error((err: unknown) => {
      console.error("[DingTalk] dd.error:", err);
      reject(err instanceof Error ? err : new Error(String(err)));
    });
  });
}

