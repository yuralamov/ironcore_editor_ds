"""GLSL 3.30 core. Один файл — чтобы viewport.py не разбухал.

Улучшения относительно старого проекта:
  * splat читается по всем 4 каналам (RGBA), а не по alpha как «код дороги»;
  * uniform-имена едины с тем, что кэширует CompiledProgram;
  * uTileSize — из bundle (не хардкод 8.0).
"""

TERRAIN_VERT = """
#version 330 core
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNormal;
layout(location = 2) in vec2 aUV;

uniform mat4 uMVP;

out vec3 vWorldPos;
out vec3 vNormal;
out vec2 vUV;

void main() {
    vWorldPos = aPos;
    vNormal = normalize(aNormal);
    vUV = aUV;
    gl_Position = uMVP * vec4(aPos, 1.0);
}
"""

TERRAIN_FRAG = """
#version 330 core
in vec3 vWorldPos;
in vec3 vNormal;
in vec2 vUV;

uniform sampler2D uSplatTex;
uniform sampler2D uGrassAlbedo;
uniform sampler2D uGrassNormal;
uniform float uTileSize;
uniform vec3 uSunDir;
uniform vec3 uCameraPos;
uniform int uIsWinter;
uniform float uFogDensity;

out vec4 FragColor;

void main() {
    vec2 grassUV = vWorldPos.xz / uTileSize;
    vec3 grassColor = texture(uGrassAlbedo, grassUV).rgb;

    vec3 nMap = texture(uGrassNormal, grassUV).rgb * 2.0 - 1.0;
    vec3 n = normalize(vNormal + vec3(nMap.x * 0.4, 0.0, nMap.y * 0.4));

    vec4 s = texture(uSplatTex, vUV);
    vec3 asphaltCol = vec3(0.16, 0.16, 0.17);
    vec3 baseCol = mix(grassColor, asphaltCol, s.b);

    float diff = max(dot(n, normalize(uSunDir)), 0.0);
    vec3 ambient = (uIsWinter == 1) ? vec3(0.55, 0.60, 0.70) : vec3(0.50, 0.55, 0.60);
    vec3 litCol = baseCol * (ambient + vec3(1.1, 1.0, 0.9) * diff);

    float dist = length(uCameraPos - vWorldPos);
    float fogFactor = 1.0 - exp(-pow(dist * uFogDensity * 1.5, 2.0));
    vec3 fogColor = (uIsWinter == 1) ? vec3(0.78, 0.83, 0.89) : vec3(0.68, 0.76, 0.84);

    FragColor = vec4(mix(litCol, fogColor, clamp(fogFactor, 0.0, 1.0)), 1.0);
}
"""

WATER_VERT = """
#version 330 core
layout(location = 0) in vec3 aPos;
layout(location = 1) in float aBedY;

uniform mat4 uMVP;
out vec3 vWorldPos;
out float vDepth;

void main() {
    vWorldPos = aPos;
    vDepth = max(0.0, -aBedY);
    gl_Position = uMVP * vec4(aPos, 1.0);
}
"""

WATER_FRAG = """
#version 330 core
in vec3 vWorldPos;
in float vDepth;

uniform vec3 uCameraPos;
uniform vec3 uSunDir;
uniform int uIsWinter;
uniform float uTime;
uniform float uFogDensity;

out vec4 FragColor;

void main() {
    if (vDepth <= 0.01) discard;
    if (uIsWinter == 1) {
        vec3 iceCol = mix(vec3(0.72, 0.84, 0.92), vec3(0.88, 0.93, 0.97), clamp(vDepth * 0.3, 0.0, 1.0));
        float dist = length(uCameraPos - vWorldPos);
        float fogF = 1.0 - exp(-pow(dist * uFogDensity, 2.0));
        FragColor = vec4(mix(iceCol, vec3(0.78, 0.83, 0.89), clamp(fogF, 0.0, 1.0)), 0.92);
        return;
    }
    float clarity = exp(-vDepth * 1.15);
    vec3 shallow = vec3(0.18, 0.52, 0.56);
    vec3 deep    = vec3(0.03, 0.12, 0.24);
    vec3 col = mix(deep, shallow, clarity);

    float wave = sin(vWorldPos.x * 0.6 + uTime * 2.0) * cos(vWorldPos.z * 0.6 - uTime * 1.5) * 0.04;
    vec3 n = normalize(vec3(wave, 1.0, wave));
    vec3 viewDir = normalize(uCameraPos - vWorldPos);
    vec3 halfVec = normalize(normalize(uSunDir) + viewDir);
    float spec = pow(max(dot(n, halfVec), 0.0), 64.0) * 0.65;
    col += vec3(1.0, 0.95, 0.85) * spec;

    float alpha = clamp(1.0 - clarity * 0.68, 0.35, 0.96);
    float dist = length(uCameraPos - vWorldPos);
    float fogF = 1.0 - exp(-pow(dist * uFogDensity, 2.0));
    FragColor = vec4(mix(col, vec3(0.68, 0.76, 0.84), clamp(fogF, 0.0, 1.0)), alpha);
}
"""

OBJECT_VERT = """
#version 330 core
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNormal;
layout(location = 2) in vec3 aColor;

uniform mat4 uMVP;
out vec3 vWorldPos;
out vec3 vNormal;
out vec3 vColor;

void main() {
    vWorldPos = aPos;
    vNormal = normalize(aNormal);
    vColor = aColor;
    gl_Position = uMVP * vec4(aPos, 1.0);
}
"""

OBJECT_FRAG = """
#version 330 core
in vec3 vWorldPos;
in vec3 vNormal;
in vec3 vColor;

uniform vec3 uSunDir;
uniform vec3 uCameraPos;
uniform int uIsWinter;
uniform float uFogDensity;

out vec4 FragColor;

void main() {
    float diff = max(dot(vNormal, normalize(uSunDir)), 0.0);
    vec3 ambient = (uIsWinter == 1) ? vec3(0.45, 0.50, 0.58) : vec3(0.35, 0.38, 0.42);
    vec3 col = vColor * (ambient + vec3(1.0, 0.95, 0.85) * diff);
    if (uIsWinter == 1 && vNormal.y > 0.55) {
        col = mix(col, vec3(0.93, 0.96, 1.0), 0.78);
    }
    float dist = length(uCameraPos - vWorldPos);
    float fogF = 1.0 - exp(-pow(dist * uFogDensity, 2.0));
    vec3 fogColor = (uIsWinter == 1) ? vec3(0.78, 0.83, 0.89) : vec3(0.68, 0.76, 0.84);
    FragColor = vec4(mix(col, fogColor, clamp(fogF, 0.0, 1.0)), 1.0);
}
"""

SKY_VERT = """
#version 330 core
layout(location = 0) in vec3 aPos;
out vec3 vWorldPos;

uniform mat4 uViewProj;

void main() {
    vWorldPos = aPos;
    gl_Position = uViewProj * vec4(aPos, 1.0);
    gl_Position.z = gl_Position.w;
}
"""

SKY_FRAG = """
#version 330 core
in vec3 vWorldPos;
out vec4 FragColor;

uniform sampler2D uSkyTex;

void main() {
    vec3 dir = normalize(vWorldPos);
    float u = 0.5 + atan(dir.z, dir.x) / (2.0 * 3.14159265);
    float v = 0.5 - asin(dir.y) / 3.14159265;
    FragColor = vec4(texture(uSkyTex, vec2(u, v)).rgb, 1.0);
}
"""
