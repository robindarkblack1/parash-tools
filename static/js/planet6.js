export function createPlanet6(THREE, scene, position) {
    const seoMaterial = new THREE.MeshStandardMaterial({
        color: 0x38bdf8,
        wireframe: true,
        emissive: 0x38bdf8,
        emissiveIntensity: 0.2
    });

    const group = new THREE.Group();
    const mesh = new THREE.Mesh(new THREE.SphereGeometry(5, 64, 64), seoMaterial);
    group.add(mesh);
    
    group.position.set(position.x, position.y, position.z);
    scene.add(group);

    return { mesh: group, hudId: 'hud-6', rotationSpeed: 0.004 };
}
