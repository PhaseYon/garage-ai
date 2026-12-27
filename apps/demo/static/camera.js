if (window.parent !== window) {
  const images = new Map();

  const sample = (name) => {
    if (!images.has(name)) {
      images.set(name, Object.assign(new Image(), { src: `/demo/samples/${name}` }));
    }
    return images.get(name);
  };

  const drawFrame = (canvas) => {
    const context = canvas.getContext("2d");
    const upc = window.parent.box;
    const isPhotoStep = document.querySelector("h1")?.textContent === "Photograph the box";
    context.fillStyle = "#8a8f98";
    context.fillRect(0, 0, canvas.width, canvas.height);
    if (!upc) {
      context.fillStyle = "#fff";
      context.font = "40px sans-serif";
      context.textAlign = "center";
      context.fillText("Pick a box", 640, 340);
      context.fillText("from the list", 640, 395);
      return;
    }
    const image = sample(isPhotoStep ? `${upc}.jpg` : `bar-${upc}.png`);
    if (!image.complete) return;
    if (isPhotoStep) context.drawImage(image, 280, 0, 720, 720);
    else context.drawImage(image, 400, 225, 480, 270);
  };

  const getUserMedia = async () => {
    const canvas = Object.assign(document.createElement("canvas"), { width: 1280, height: 720 });
    drawFrame(canvas);
    const timer = setInterval(() => drawFrame(canvas), 60);
    const stream = canvas.captureStream(20);
    const [track] = stream.getVideoTracks();
    const stop = track.stop.bind(track);
    track.stop = () => {
      clearInterval(timer);
      stop();
    };
    return stream;
  };

  const givePhoto = async (event) => {
    const input = event.target;
    const upc = window.parent.box;
    if (!upc || input.type !== "file") return;
    event.preventDefault();
    const isBarcode = /barcode/i.test(input.closest("label")?.textContent);
    const name = isBarcode ? `bar-${upc}.png` : `${upc}.jpg`;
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
  Object.defineProperty(navigator, "mediaDevices", { value: { getUserMedia } });
  document.addEventListener("click", givePhoto, true);
}
