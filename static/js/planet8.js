export function createPlanet8(THREE, scene, position, uniforms) {
    // This GLSL code contains the divine blueprint for our gas giant's texture.
    // It uses multiple layers of simplex noise (snoise) to create a realistic, turbulent atmosphere.
    const noiseGLSL = `
        // Simplex Noise function, a cornerstone of procedural generation for its organic look.
        vec4 permute(vec4 x){return mod(((x*34.0)+1.0)*x, 289.0);}
        float snoise(vec2 v){
          const vec4 C = vec4(0.211324865405187, 0.366025403784439, -0.577350269189626, 0.024390243902439);
          vec2 i  = floor(v + dot(v, C.yy));
          vec2 x0 = v -   i + dot(i, C.xx);
          vec2 i1;
          i1 = (x0.x > x0.y) ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
          vec4 x12 = x0.xyxy + C.xxzz;
          x12.xy -= i1;
          i = mod(i, 289.0);
          vec3 p = permute( permute( i.y + vec3(0.0, i1.y, 1.0 ))
                + i.x + vec3(0.0, i1.x, 1.0 ));
          vec3 m = max(0.5 - vec3(dot(x0,x0), dot(x12.xy,x12.xy), dot(x12.zw,x12.zw)), 0.0);
          m = m*m;
          m = m*m;
          vec3 x = 2.0 * fract(p * C.www) - 1.0;
          vec3 h = abs(x) - 0.5;
          vec3 ox = floor(x + 0.5);
          vec3 a0 = x - ox;
          m *= 1.79284291400159 - 0.85373472095314 * ( a0*a0 + h*h );
          vec3 g;
          g.x  = a0.x  * x0.x  + h.x  * x0.y;
          g.yz = a0.yz * x12.xz + h.yz * x12.yw;
          return 130.0 * dot(m, g);
        }
    `;

    // The main material for the planet, using our custom shaders.
    const gasMaterial = new THREE.ShaderMaterial({
        uniforms: { uTime: uniforms.uTime },
        vertexShader: `
            varying vec2 vUv;
            void main() {
                vUv = uv;
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }
        `,
        fragmentShader: `
            uniform float uTime;
            varying vec2 vUv;
            ${noiseGLSL}

            // Fractional Brownian Motion (fbm) - layering noise for more detail.
            float fbm(vec2 p) {
                float f = 0.0;
                mat2 m = mat2( 1.6,  1.2, -1.2,  1.6 ); // Rotation matrix to add turbulence
                f += 0.5000 * snoise(p); p = m * p;
                f += 0.2500 * snoise(p); p = m * p;
                f += 0.1250 * snoise(p); p = m * p;
                f += 0.0625 * snoise(p);
                return f / 0.9375;
            }

            void main() {
                vec2 uv = vUv;

                // --- Atmospheric Bands ---
                // We stretch the y-coordinate to create horizontal bands.
                vec2 band_uv = vec2(uv.x, uv.y * 2.0);
                // The bands drift horizontally at different speeds based on latitude.
                float latitude_factor = sin(uv.y * 3.14159);
                band_uv.x += uTime * 0.05 * latitude_factor;
                float band_noise = fbm(band_uv * 4.0);

                // Define a richer color palette for the bands.
                vec3 color1 = vec3(0.82, 0.71, 0.55); // Light Brown
                vec3 color2 = vec3(0.65, 0.50, 0.39); // Dark Brown
                vec3 color3 = vec3(0.95, 0.90, 0.80); // White/Cream
                vec3 color = mix(color1, color2, smoothstep(-0.2, 0.2, band_noise));
                color = mix(color, color3, smoothstep(0.4, 0.5, band_noise));

                // --- Swirling Storms ---
                // We add another layer of noise with rotating coordinates to simulate smaller storms.
                vec2 storm_uv = uv * 10.0;
                float angle = snoise(vec2(storm_uv.x, storm_uv.y + uTime * 0.1)) * 3.14;
                mat2 rotation_matrix = mat2(cos(angle), -sin(angle), sin(angle), cos(angle));
                storm_uv = rotation_matrix * storm_uv;
                float storm_noise = fbm(storm_uv);
                color = mix(color, color3, smoothstep(0.6, 0.8, storm_noise) * 0.5);

                // --- The Great Red Spot ---
                // We define an oval area and mix in a swirling red color.
                vec2 spot_uv = uv - vec2(0.7, 0.6); // Position of the spot
                float spot_dist = length(spot_uv * vec2(1.0, 2.0)); // Oval shape
                float spot_intensity = 1.0 - smoothstep(0.0, 0.15, spot_dist);
                
                if (spot_intensity > 0.0) {
                    vec2 spot_swirl_uv = spot_uv * 20.0;
                    float spot_angle = uTime * -0.5;
                    mat2 spot_rotation = mat2(cos(spot_angle), -sin(spot_angle), sin(spot_angle), cos(spot_angle));
                    spot_swirl_uv = spot_rotation * spot_swirl_uv;
                    float spot_noise = fbm(spot_swirl_uv);
                    vec3 spot_color = mix(vec3(0.6, 0.2, 0.1), vec3(0.9, 0.5, 0.3), spot_noise);
                    color = mix(color, spot_color, spot_intensity);
                }

                gl_FragColor = vec4(color, 1.0);
            }
        `
    });

    // We create a group to hold the planet and its atmosphere.
    const group = new THREE.Group();
    const mesh = new THREE.Mesh(new THREE.SphereGeometry(8, 128, 128), gasMaterial);
    group.add(mesh);

    // The atmosphere gives the planet a soft glow around the edge.
    const atmosphereMaterial = new THREE.ShaderMaterial({
        vertexShader: `
            varying vec3 vNormal;
            void main() {
                vNormal = normalize(normalMatrix * normal);
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }
        `,
        fragmentShader: `
            varying vec3 vNormal;
            void main() {
                float intensity = pow(0.6 - dot(vNormal, vec3(0.0, 0.0, 1.0)), 2.0);
                gl_FragColor = vec4(0.3, 0.6, 1.0, 1.0) * intensity;
            }
        `,
        blending: THREE.AdditiveBlending,
        side: THREE.BackSide
    });
    const atmosphere = new THREE.Mesh(new THREE.SphereGeometry(8 * 1.05, 128, 128), atmosphereMaterial);
    group.add(atmosphere);

    group.position.set(position.x, position.y, position.z);
    scene.add(group);

    // We return the created object so the main script can animate it.
    return { mesh: group, hudId: 'hud-8', rotationSpeed: 0.002 };
}
