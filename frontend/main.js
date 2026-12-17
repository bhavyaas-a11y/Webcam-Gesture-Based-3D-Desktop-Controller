
import * as THREE from "three";

const container = document.getElementById("scene");
const gestureLabel = document.getElementById("gesture");
const connectionLabel = document.getElementById("connection");

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x182338);

const camera = new THREE.PerspectiveCamera(
    70,
    container.clientWidth / container.clientHeight,
    0.1,
    100
);
camera.position.z = 5;

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(container.clientWidth, container.clientHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
container.appendChild(renderer.domElement);

scene.add(new THREE.AmbientLight(0xffffff, 1.5));

const light = new THREE.DirectionalLight(0xffffff, 2);
light.position.set(3, 4, 5);
scene.add(light);

const geometry = new THREE.BoxGeometry(1.3, 1.3, 1.3);
const material = new THREE.MeshStandardMaterial({
    color: 0x38bdf8,
    metalness: 0.25,
    roughness: 0.35
});

const cube = new THREE.Mesh(geometry, material);
scene.add(cube);

let grabbed = false;
let previousGesture = "UNKNOWN";
let targetX = 0;
let targetY = 0;
let rotating = false;

const socket = new WebSocket("ws://localhost:8765");

socket.onopen = () => {
    connectionLabel.textContent = "Connected to Python controller";
    connectionLabel.style.color = "#4ade80";
};

socket.onclose = () => {
    connectionLabel.textContent = "Disconnected — restart the Python controller";
    connectionLabel.style.color = "#f87171";
};

socket.onerror = () => {
    connectionLabel.textContent = "Connection error";
};

socket.onmessage = (event) => {
    const data = JSON.parse(event.data);
    const gesture = data.gesture || "UNKNOWN";

    gestureLabel.textContent = gesture;

    if (gesture === "POINTING" && data.x !== null && data.y !== null) {
        targetX = (data.x - 0.5) * 5;
        targetY = -(data.y - 0.5) * 3;
        grabbed = true;
    }

    if (gesture === "PINCH" && previousGesture !== "PINCH") {
        grabbed = !grabbed;
    }

    if (gesture === "OPEN PALM" && previousGesture !== "OPEN PALM") {
        cube.position.set(0, 0, 0);
        cube.rotation.set(0, 0, 0);
        grabbed = false;
    }

    rotating = gesture === "PEACE SIGN";
    previousGesture = gesture;
};

function animate() {
    requestAnimationFrame(animate);

    if (grabbed) {
        cube.position.x += (targetX - cube.position.x) * 0.15;
        cube.position.y += (targetY - cube.position.y) * 0.15;
    }

    if (rotating) {
        cube.rotation.x += 0.025;
        cube.rotation.y += 0.035;
    }

    renderer.render(scene, camera);
}

animate();

window.addEventListener("resize", () => {
    camera.aspect = container.clientWidth / container.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(container.clientWidth, container.clientHeight);
});