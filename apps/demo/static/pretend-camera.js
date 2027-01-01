if (window.parent !== window) {
  const phoneLook = new CSSStyleSheet();
  phoneLook.replaceSync("html { scrollbar-width: none; }");
  document.adoptedStyleSheets.push(phoneLook);

  const images = new Map();
  const lenses = [
    { deviceId: "wide", label: "camera 2, facing back" },
    { deviceId: "main", label: "camera 0, facing back" },
  ];
  let flashlight = false;

  const sample = (name) => {
    if (!images.has(name)) {
      const image = Object.assign(new Image(), { src: `/demo/samples/${name}` });
      image.onerror = () => images.delete(name);
      images.set(name, image);
    }
    return images.get(name);
  };

  const sampleName = () => {
    const wantsLabel = /label|text/i.test(document.querySelector("h1")?.textContent);
    return `${window.parent.box}${wantsLabel ? "-label" : ""}.jpg`;
  };

  const drawFrame = (canvas) => {
    const context = canvas.getContext("2d");
    context.fillStyle = "#8a8f98";
    context.fillRect(0, 0, canvas.width, canvas.height);
    if (!window.parent.box) {
      context.fillStyle = "#fff";
      context.font = "40px sans-serif";
      context.textAlign = "center";
      context.fillText("Pick a box", 640, 340);
      context.fillText("from the list", 640, 395);
      return;
    }
    const image = sample(sampleName());
    if (!image.naturalWidth) return;
    const width = (image.width * 720) / image.height;
    context.drawImage(image, (1280 - width) / 2, 0, width, 720);
  };

  const getUserMedia = async ({ video }) => {
    const deviceId = video.deviceId?.exact ?? "wide";
    const canvas = Object.assign(document.createElement("canvas"), { width: 1280, height: 720 });
    drawFrame(canvas);
    const timer = setInterval(() => drawFrame(canvas), 60);
    const stream = canvas.captureStream(20);
    const [track] = stream.getVideoTracks();
    const stop = track.stop.bind(track);
    track.getCapabilities = () => (deviceId === "main" ? { torch: true } : {});
    track.getSettings = () => ({ deviceId, torch: flashlight });
    track.applyConstraints = async ({ advanced }) => {
      flashlight = advanced[0].torch;
    };
    track.stop = () => {
      flashlight = false;
      clearInterval(timer);
      stop();
    };
    return stream;
  };

  const givePhoto = async (event) => {
    const input = event.target;
    if (!window.parent.box || input.type !== "file") return;
    event.preventDefault();
    const name = sampleName();
    const photo = await (await fetch(`/demo/samples/${name}`)).blob();
    const files = new DataTransfer();
    files.items.add(new File([photo], name, { type: photo.type }));
    input.files = files.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  };

  const realMatchMedia = window.matchMedia.bind(window);
  window.matchMedia = (query) =>
    query.includes("coarse")
      ? { matches: true, addEventListener() {}, removeEventListener() {} }
      : realMatchMedia(query);
  const mediaDevices = {
    getUserMedia,
    enumerateDevices: async () => lenses,
    getSupportedConstraints: () => ({ torch: true }),
  };
  Object.defineProperty(navigator, "mediaDevices", { value: mediaDevices });
  document.addEventListener("click", givePhoto, true);
}
