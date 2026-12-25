import { prepareZXingModule, readBarcodes } from "zxing-wasm/reader";

const wasmUrl = new URL("zxing-wasm/reader/zxing_reader.wasm", import.meta.url).href;

prepareZXingModule({ overrides: { locateFile: () => wasmUrl } });

export async function decodeBarcode(image: Blob | ImageData): Promise<string | undefined> {
  const [result] = await readBarcodes(image, {
    formats: ["UPCA", "EAN13"],
    maxNumberOfSymbols: 1,
  });
  return result?.text.replace(/^0(?=\d{12}$)/, "");
}
