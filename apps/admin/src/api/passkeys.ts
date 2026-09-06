import type {components} from "./generated/admin-v1";

type PasskeyOptionsView =
  components["schemas"]["tuntun_core.api.auth_dtos.PasskeyOptionsView"];
type PasskeyAssertionApi =
  components["schemas"]["tuntun_core.api.auth_dtos.PasskeyAssertionApi"];
type PasskeyRegistrationApi =
  components["schemas"]["tuntun_core.api.auth_dtos.PasskeyRegistrationApi"];
type PasskeyTransport = PasskeyRegistrationApi["transports"][number];
type Payload<T> = Omit<T, "$defs">;

export type LoopbackDpopProofInput = {
  privateKey: CryptoKey;
  token: string;
  nonce: string;
  method: string;
  url: string;
  body: BufferSource;
  jti?: string;
  now?: Date;
};

type CredentialDescriptorJson = Omit<PublicKeyCredentialDescriptor, "id"> & {
  id: string;
};

type RegistrationOptionsJson = Omit<
  PublicKeyCredentialCreationOptions,
  "challenge" | "excludeCredentials" | "user"
> & {
  challenge: string;
  excludeCredentials?: CredentialDescriptorJson[];
  user: Omit<PublicKeyCredentialUserEntity, "id"> & {id: string};
};

type AssertionOptionsJson = Omit<
  PublicKeyCredentialRequestOptions,
  "allowCredentials" | "challenge"
> & {
  allowCredentials?: CredentialDescriptorJson[];
  challenge: string;
};

const allowedTransports = new Set<PasskeyTransport>([
  "ble",
  "hybrid",
  "internal",
  "nfc",
  "usb",
]);

export const decodeRegistrationOptions = (
  view: Payload<PasskeyOptionsView>,
): PublicKeyCredentialCreationOptions => {
  const payload = decodeOptionsJson<RegistrationOptionsJson>(view);
  return {
    ...payload,
    challenge: decodeBase64Url(payload.challenge),
    user: {
      ...payload.user,
      id: decodeBase64Url(payload.user.id),
    },
    excludeCredentials: payload.excludeCredentials?.map(decodeCredentialDescriptor),
  };
};

export const decodeAssertionOptions = (
  view: Payload<PasskeyOptionsView>,
): PublicKeyCredentialRequestOptions => {
  const payload = decodeOptionsJson<AssertionOptionsJson>(view);
  return {
    ...payload,
    challenge: decodeBase64Url(payload.challenge),
    allowCredentials: payload.allowCredentials?.map(decodeCredentialDescriptor),
  };
};

export const encodeRegistrationCredential = (
  credential: PublicKeyCredential,
): Payload<PasskeyRegistrationApi> => {
  const response = credential.response as AuthenticatorAttestationResponse;
  if (!("attestationObject" in response)) {
    throw new TypeError("passkey registration response is missing attestationObject");
  }
  return {
    credential_id_b64: encodeBase64(credential.rawId),
    client_data_json_b64: encodeBase64(response.clientDataJSON),
    attestation_object_b64: encodeBase64(response.attestationObject),
    transports: transportValues(response),
  };
};

export const encodeAssertionCredential = (
  credential: PublicKeyCredential,
): Payload<PasskeyAssertionApi> => {
  const response = credential.response as AuthenticatorAssertionResponse;
  if (!("authenticatorData" in response) || !("signature" in response)) {
    throw new TypeError("passkey assertion response is missing authenticator data");
  }
  return {
    credential_id_b64: encodeBase64(credential.rawId),
    client_data_json_b64: encodeBase64(response.clientDataJSON),
    authenticator_data_b64: encodeBase64(response.authenticatorData),
    signature_b64: encodeBase64(response.signature),
    user_handle_b64: response.userHandle ? encodeBase64(response.userHandle) : null,
  };
};

export const generateLoopbackProofKeyPair = async (): Promise<CryptoKeyPair> =>
  crypto.subtle.generateKey(
    {name: "ECDSA", namedCurve: "P-256"},
    false,
    ["sign", "verify"],
  );

export const exportLoopbackProofPublicKeyB64 = async (
  publicKey: CryptoKey,
): Promise<string> => {
  const jwk = await crypto.subtle.exportKey("jwk", publicKey);
  if (
    jwk.kty !== "EC" ||
    jwk.crv !== "P-256" ||
    typeof jwk.x !== "string" ||
    typeof jwk.y !== "string"
  ) {
    throw new TypeError("loopback proof key must be public P-256");
  }
  const publicJwk = JSON.stringify({
    crv: "P-256",
    kty: "EC",
    x: jwk.x,
    y: jwk.y,
  });
  return encodeBase64(encodeUtf8(publicJwk));
};

export const signLoopbackDpopProof = async ({
  privateKey,
  token,
  nonce,
  method,
  url,
  body,
  jti = crypto.randomUUID(),
  now = new Date(),
}: LoopbackDpopProofInput): Promise<string> => {
  const bodyBytes = bufferSourceBytes(body);
  const payload = JSON.stringify({
    ath: encodeBase64Url(await sha256(new TextEncoder().encode(token))),
    body_sha256: encodeBase64Url(await sha256(bodyBytes)),
    htm: method.toUpperCase(),
    htu: url,
    iat: Math.floor(now.getTime() / 1000),
    jti,
    nonce,
  v: 1,
  });
  const payloadBytes = encodeUtf8(payload);
  const signature = await crypto.subtle.sign(
    {name: "ECDSA", hash: "SHA-256"},
    privateKey,
    payloadBytes,
  );
  return `tuntun-dpop-v1.${encodeBase64Url(payloadBytes)}.${encodeBase64Url(signature)}`;
};

const decodeOptionsJson = <T>(view: Payload<PasskeyOptionsView>): T => {
  const raw = decodeBase64(view.public_key_options_json_b64);
  return JSON.parse(new TextDecoder().decode(raw)) as T;
};

const decodeCredentialDescriptor = (
  descriptor: CredentialDescriptorJson,
): PublicKeyCredentialDescriptor => ({
  ...descriptor,
  id: decodeBase64Url(descriptor.id),
});

const transportValues = (
  response: AuthenticatorAttestationResponse,
): PasskeyTransport[] => {
  const getTransports = response.getTransports;
  if (typeof getTransports !== "function") {
    return [];
  }
  return getTransports.call(response).filter((transport): transport is PasskeyTransport =>
    allowedTransports.has(transport as PasskeyTransport),
  );
};

const decodeBase64 = (value: string): Uint8Array<ArrayBuffer> => {
  const binary = globalThis.atob(value);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return bytes;
};

const decodeBase64Url = (value: string): ArrayBuffer => {
  const padded = value.padEnd(value.length + ((4 - (value.length % 4)) % 4), "=");
  const standard = padded.replace(/-/g, "+").replace(/_/g, "/");
  return decodeBase64(standard).buffer;
};

const encodeBase64 = (value: BufferSource): string => {
  const bytes = bufferSourceBytes(value);
  let binary = "";
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return globalThis.btoa(binary);
};

const encodeBase64Url = (value: BufferSource): string =>
  encodeBase64(value)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");

const sha256 = async (value: BufferSource): Promise<Uint8Array<ArrayBuffer>> =>
  new Uint8Array(await crypto.subtle.digest("SHA-256", bufferSourceBytes(value).buffer));

const encodeUtf8 = (value: string): Uint8Array<ArrayBuffer> => {
  const raw = new TextEncoder().encode(value);
  return copyBytes(raw);
};

const bufferSourceBytes = (value: BufferSource): Uint8Array<ArrayBuffer> => {
  if (ArrayBuffer.isView(value)) {
    return copyBytes(new Uint8Array(value.buffer, value.byteOffset, value.byteLength));
  }
  return copyBytes(new Uint8Array(value));
};

const copyBytes = (value: Uint8Array): Uint8Array<ArrayBuffer> => {
  const bytes = new Uint8Array(value.byteLength);
  bytes.set(value);
  return bytes;
};
