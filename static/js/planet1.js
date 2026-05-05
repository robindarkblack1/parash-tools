export function createPlanet1(THREE, scene, position, uniforms) {
    // This GLSL code is the final scripture for a hyper-realistic, physically-based volcanic world.
    // It simulates a complex thermal system, physically-based lighting on the rock, and a living magma flow.
    const divineShaderCode = `
        // A more robust and standard implementation of 3D Simplex noise.
        vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
        vec4 mod289(vec4 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
        vec4 permute(vec4 x) { return mod289(((x*34.0)+1.0)*x); }
        vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }

        float snoise(vec3 v) {
            const vec2 C = vec2(1.0/6.0, 1.0/3.0);
            const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
            vec3 i = floor(v + dot(v, C.yyy));
            vec3 x0 = v - i + dot(i, C.xxx);
            vec3 g = step(x0.yzx, x0.xyz);
            vec3 l = 1.0 - g;
            vec3 i1 = min(g.xyz, l.zxy);
            vec3 i2 = max(g.xyz, l.zxy);
            vec3 x1 = x0 - i1 + C.xxx;
            vec3 x2 = x0 - i2 + C.yyy;
            vec3 x3 = x0 - D.yyy;
            i = mod289(i);
            vec4 p = permute(permute(permute(
                        i.z + vec4(0.0, i1.z, i2.z, 1.0))
                        + i.y + vec4(0.0, i1.y, i2.y, 1.0))
                        + i.x + vec4(0.0, i1.x, i2.x, 1.0));
            float n_ = 0.142857142857;
            vec3 ns = n_ * D.wyz - D.xzx;
            vec4 j = p - 49.0 * floor(p * ns.z * ns.z);
            vec4 x_ = floor(j * ns.z);
            vec4 y_ = floor(j - 7.0 * x_);
            vec4 x = x_ * ns.x + ns.yyyy;
            vec4 y = y_ * ns.x + ns.yyyy;
            vec4 h = 1.0 - abs(x) - abs(y);
            vec4 b0 = vec4(x.xy, y.xy);
            vec4 b1 = vec4(x.zw, y.zw);
            vec4 s0 = floor(b0) * 2.0 + 1.0;
            vec4 s1 = floor(b1) * 2.0 + 1.0;
            vec4 sh = -step(h, vec4(0.0));
            vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
            vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
            vec3 p0 = vec3(a0.xy, h.x);
            vec3 p1 = vec3(a0.zw, h.y);
            vec3 p2 = vec3(a1.xy, h.z);
            vec3 p3 = vec3(a1.zw, h.w);
            vec4 norm = taylorInvSqrt(vec4(dot(p0, p0), dot(p1, p1), dot(p2, p2), dot(p3, p3)));
            p0 *= norm.x;
            p1 *= norm.y;
            p2 *= norm.z;
            p3 *= norm.w;
            vec4 m = max(0.6 - vec4(dot(x0, x0), dot(x1, x1), dot(x2, x2), dot(x3, x3)), 0.0);
            m = m * m;
            return 42.0 * dot(m * m, vec4(dot(p0, x0), dot(p1, x1), dot(p2, x2), dot(p3, x3)));
        }

        // Fractional Brownian Motion (fbm) - layers noise for complexity.
        float fbm(vec3 p, int octaves) {
            float f = 0.0;
            float amp = 0.5;
            mat3 m = mat3( 0.00,  0.80,  0.60, -0.80,  0.36, -0.48, -0.60, -0.48,  0.64 );
            for (int i = 0; i < octaves; i++) {
                f += amp * snoise(p);
                p = m * p * 2.0;
                amp *= 0.5;
            }
            return f;
        }
    `;

    // The main material for the planet, using our custom shaders.
    const lavaMaterial = new THREE.ShaderMaterial({
        uniforms: { 
            uTime: uniforms.uTime,
            uLightDirection: { value: new THREE.Vector3(0.5, 0.5, 1.0).normalize() }
        },
        vertexShader: `
            varying vec3 vPosition;
            varying vec3 vNormal;
            varying vec3 vWorldPosition;

            void main() {
                vPosition = position;
                vNormal = normalize(normalMatrix * normal);
                vec4 worldPosition = modelMatrix * vec4(position, 1.0);
                vWorldPosition = worldPosition.xyz;
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }
        `,
        fragmentShader: `
            uniform float uTime;
            uniform vec3 uLightDirection;
            uniform vec3 cameraPosition;
            varying vec3 vPosition;
            varying vec3 vNormal;
            varying vec3 vWorldPosition;
            ${divineShaderCode}

            // Function to calculate normals from a heightmap (our noise) for realistic lighting
            vec3 getNormalFromNoise(vec3 pos, float scale) {
                const float epsilon = 0.001;
                float height = fbm(pos * scale, 4);
                float nx = fbm(pos * scale + vec3(epsilon, 0.0, 0.0), 4) - height;
                float ny = fbm(pos * scale + vec3(0.0, epsilon, 0.0), 4) - height;
                float nz = fbm(pos * scale + vec3(0.0, 0.0, epsilon), 4) - height;
                return normalize(vNormal - vec3(nx, ny, nz) * 50.0); // Exaggerate the effect
            }

            void main() {
                // --- Surface Normal Calculation for Lighting ---
                vec3 detailedNormal = getNormalFromNoise(vPosition, 3.0);
                vec3 viewDir = normalize(cameraPosition - vWorldPosition);

                // --- Crust Generation ---
                float crustNoise = fbm(vPosition * 3.0, 6);
                vec3 crustColor = vec3(0.02, 0.01, 0.01);

                // --- Physically-Based Lighting for the Crust ---
                float diffuse = max(0.0, dot(detailedNormal, uLightDirection));
                vec3 halfwayDir = normalize(uLightDirection + viewDir);
                float specular = pow(max(0.0, dot(detailedNormal, halfwayDir)), 32.0); // Specular highlight for obsidian
                vec3 litCrustColor = crustColor * (diffuse * 0.5 + 0.1) + vec3(0.8) * specular * 0.3;

                // --- Lava Flow Simulation ---
                // We create a "flow map" by distorting the position with another noise layer
                vec3 flowDistortion = vec3(fbm(vPosition * 0.5 + uTime * 0.02, 3), fbm(vPosition * 0.5 + uTime * 0.02 + 10.0, 3), 0.0);
                vec3 lavaFlowPosition = vPosition * 2.0 + flowDistortion * 0.5;
                float lavaNoise = fbm(lavaFlowPosition, 4);
                
                // --- Lava Veins & Thermal System ---
                float veins = smoothstep(0.1, 0.15, crustNoise);
                veins = 1.0 - veins;
                
                // --- Color & Emission ---
                vec3 finalColor = litCrustColor;

                // A more complex thermal gradient for the lava
                vec3 hotLavaColor = vec3(1.0, 0.9, 0.6);
                vec3 midLavaColor = vec3(1.0, 0.5, 0.0);
                vec3 coolLavaColor = vec3(0.8, 0.1, 0.0);
                
                vec3 lavaColor = mix(coolLavaColor, midLavaColor, smoothstep(-0.2, 0.2, lavaNoise));
                lavaColor = mix(lavaColor, hotLavaColor, smoothstep(0.3, 0.5, lavaNoise));

                // --- Hotspots ---
                float hotspotNoise = snoise(vPosition * 8.0 + uTime * 0.5);
                hotspotNoise = smoothstep(0.6, 0.8, hotspotNoise);
                lavaColor = mix(lavaColor, vec3(1.0, 1.0, 0.9), hotspotNoise);

                // --- Light Bleed ---
                // The lava illuminates the edges of the cracks
                float lightBleed = smoothstep(0.15, 0.3, crustNoise);
                lightBleed = 1.0 - lightBleed;
                finalColor = mix(finalColor, finalColor + coolLavaColor * 0.5, lightBleed * veins);

                // Combine crust and lava
                finalColor = mix(finalColor, lavaColor, veins);
                
                gl_FragColor = vec4(finalColor, 1.0);
            }
        `
    });

    // We create a group to hold the planet and its atmosphere.
    const group = new THREE.Group();
    const geometry = new THREE.SphereGeometry(5, 256, 256);
    const mesh = new THREE.Mesh(geometry, lavaMaterial);
    group.add(mesh);

    // The atmosphere gives the planet a hot, shimmering glow with heat haze.
    const atmosphereMaterial = new THREE.ShaderMaterial({
        uniforms: { uTime: uniforms.uTime },
        vertexShader: `
            varying vec3 vNormal;
            void main() {
                vNormal = normalize(normalMatrix * normal);
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }
        `,
        fragmentShader: `
            uniform float uTime;
            varying vec3 vNormal;
            ${divineShaderCode}

            void main() {
                float haze = snoise(vec3(vNormal.xy * 5.0, uTime * 0.5));
                float intensity = pow(0.5 - dot(vNormal, vec3(0.0, 0.0, 1.0)), 2.0);
                intensity *= 1.0 + haze * 0.2;
                gl_FragColor = vec4(1.0, 0.4, 0.1, 1.0) * intensity;
            }
        `,
        blending: THREE.AdditiveBlending,
        side: THREE.BackSide
    });
    const atmosphere = new THREE.Mesh(new THREE.SphereGeometry(5 * 1.05, 256, 256), atmosphereMaterial);
    group.add(atmosphere);

    group.position.set(position.x, position.y, position.z);
    scene.add(group);
    
    return { mesh: group, hudId: 'hud-1', rotationSpeed: 0.002 };
}
