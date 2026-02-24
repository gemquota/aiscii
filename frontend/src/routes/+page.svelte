<script>
    import { fade, fly, slide } from 'svelte/transition';
    import { onMount } from 'svelte';

    // State
    let url = 'https://www.youtube.com/watch?v=TuJqUvBj4rE';
    let localPath = '';
    let sourceType = 'youtube'; // youtube, local
    let start = '';
    let end = '';
    
    // Config
    let config = {
        cols: 120,
        rows: 40,
        font_scale: 0.9,
        edge_threshold: 500,
        motion_threshold: 2.0,
        contrast: 1.0,
        saturation: 1.0
    };

    let state = 'input'; // input, telemetry, playback
    let logs = [];
    let progress = 0;
    let currentStatus = 'Ready';
    let renders = [];
    let showSource = true;
    let gridCols = 2;
    let presets = [];
    let newPresetName = '';

    // Players
    let isPlaying = false;
    let currentTime = 0;
    let duration = 0;
    let videoElements = [];
    let previewImage = '';

    onMount(async () => {
        try {
            const res = await fetch('/api/backups');
            const backups = await res.json();
            const saved = localStorage.getItem('ulmvs_presets');
            if (saved) presets = JSON.parse(saved);
        } catch (e) {}
    });

    // Preview
    let previewTimeout;
    $: if (state === 'input' && (config.cols || config.rows || config.font_scale || config.edge_threshold || config.contrast || config.saturation)) {
        clearTimeout(previewTimeout);
        previewTimeout = setTimeout(updatePreview, 500);
    }

    async function updatePreview() {
        try {
            const res = await fetch('/api/preview', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    url: sourceType === 'youtube' ? url : null,
                    local_path: sourceType === 'local' ? localPath : null,
                    ...config
                })
            });
            const data = await res.json();
            if (data.image) previewImage = data.image;
        } catch (e) {}
    }

    async function startProcess() {
        state = 'telemetry';
        logs = ['Starting process...'];
        progress = 0;
        
        try {
            const body = { 
                start, end,
                ...config
            };
            if (sourceType === 'youtube') body.url = url;
            else body.local_path = localPath;

            const res = await fetch('/api/render', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(body)
            });
            const data = await res.json();
            if (data.error) {
                logs = [...logs, `Error: ${data.error}`];
                return;
            }
            connectWS(data.task_id);
        } catch (e) {
            logs = [...logs, `Connection Error: ${e.message}`];
        }
    }

    function connectWS(id) {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const ws = new WebSocket(`${protocol}//${window.location.host}/ws/${id}`);
        
        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            logs = [...logs, data.status];
            currentStatus = data.status;

            const pctMatch = data.status.match(/\((\d+)%\)/);
            if (pctMatch) progress = parseInt(pctMatch[1]);
            
            if (data.status === 'Done') {
                progress = 100;
                addResult(id);
            }
        };
    }

    function addResult(id) {
        renders = [...renders, {
            id,
            src: `/api/download/output_${id}.mp4`,
            config: { ...config },
            name: `Render ${renders.length + 1}`
        }];
        setTimeout(() => state = 'playback', 800);
    }

    function savePreset() {
        if (!newPresetName) return;
        presets = [...presets, { name: newPresetName, config: { ...config } }];
        localStorage.setItem('ulmvs_presets', JSON.stringify(presets));
        newPresetName = '';
    }

    function loadPreset(p) {
        config = { ...p.config };
    }

    function reset() {
        config = { cols: 120, rows: 40, font_scale: 0.9, edge_threshold: 500, motion_threshold: 2.0, contrast: 1.0, saturation: 1.0 };
    }

    function togglePlayback() {
        isPlaying = !isPlaying;
        videoElements.forEach(v => v && (isPlaying ? v.play() : v.pause()));
    }

    function seek(e) {
        const time = parseFloat(e.target.value);
        videoElements.forEach(v => v && (v.currentTime = time));
    }

    function updateTime(e) {
        if (e.target.paused && !isPlaying) return;
        currentTime = e.target.currentTime;
        duration = e.target.duration;
    }
</script>

<main class="min-h-screen bg-black text-zinc-400 p-6 selection:bg-white selection:text-black">
    
    {#if state === 'input'}
        <div class="max-w-6xl mx-auto py-12 grid grid-cols-1 lg:grid-cols-2 gap-12" in:fade>
            <div class="space-y-8">
                <div>
                    <h1 class="text-5xl font-bold text-white tracking-tighter">AISCII</h1>
                    <p class="text-zinc-600 text-xs uppercase tracking-widest font-bold">Version 0.2.01</p>
                </div>

                <div class="bg-zinc-900/40 border border-zinc-800 p-8 rounded-2xl space-y-6">
                    <div class="flex p-1 bg-black rounded-lg border border-zinc-800 text-[10px] font-bold uppercase">
                        <button on:click={() => sourceType = 'youtube'} class="flex-1 py-2 rounded-md {sourceType === 'youtube' ? 'bg-zinc-800 text-white' : 'text-zinc-600'}">YouTube</button>
                        <button on:click={() => sourceType = 'local'} class="flex-1 py-2 rounded-md {sourceType === 'local' ? 'bg-zinc-800 text-white' : 'text-zinc-600'}">Local</button>
                    </div>

                    <div class="space-y-4">
                        {#if sourceType === 'youtube'}
                            <input bind:value={url} placeholder="URL" class="w-full bg-black border border-zinc-800 text-white px-4 py-3 rounded-xl outline-none focus:border-zinc-600 transition-all" />
                        {:else}
                            <input bind:value={localPath} placeholder="Local path" class="w-full bg-black border border-zinc-800 text-white px-4 py-3 rounded-xl outline-none focus:border-zinc-600 transition-all" />
                        {/if}
                        
                        <div class="flex gap-4">
                            <input bind:value={start} placeholder="Start" class="w-1/2 bg-black border border-zinc-800 text-white px-4 py-3 rounded-xl outline-none" />
                            <input bind:value={end} placeholder="End" class="w-1/2 bg-black border border-zinc-800 text-white px-4 py-3 rounded-xl outline-none" />
                        </div>
                    </div>

                    <div class="grid grid-cols-2 gap-6 pt-4 border-t border-zinc-800">
                        {#each Object.entries(config) as [key, val]}
                            <div class="space-y-2">
                                <div class="flex justify-between text-[10px] uppercase font-bold text-zinc-500">
                                    <label>{key.replace('_', ' ')}</label>
                                    <span class="text-white font-mono">{val}</span>
                                </div>
                                <input type="range" 
                                    min={key.includes('threshold') ? (key.includes('edge') ? 100 : 0.1) : (key.includes('scale') ? 0.1 : (key === 'cols' ? 40 : (key === 'rows' ? 20 : 0.1)))} 
                                    max={key.includes('threshold') ? (key.includes('edge') ? 2000 : 10) : (key.includes('scale') ? 2.0 : (key === 'cols' ? 300 : (key === 'rows' ? 150 : 3.0)))} 
                                    step={key === 'cols' || key === 'rows' ? 1 : 0.1}
                                    bind:value={config[key]} 
                                    class="w-full accent-white" />
                            </div>
                        {/each}
                    </div>

                    <div class="pt-4 border-t border-zinc-800 space-y-4">
                        <div class="flex gap-2">
                            <input bind:value={newPresetName} placeholder="Preset name" class="flex-1 bg-black border border-zinc-800 text-white px-3 py-2 rounded-lg text-xs outline-none" />
                            <button on:click={savePreset} class="px-4 py-2 bg-zinc-800 text-white rounded-lg text-[10px] uppercase font-bold">Save</button>
                        </div>
                        <div class="flex flex-wrap gap-2">
                            {#each presets as p}
                                <button on:click={() => loadPreset(p)} class="px-3 py-1 border border-zinc-800 rounded-full text-[9px] uppercase hover:bg-zinc-800 transition-all">{p.name}</button>
                            {/each}
                            <button on:click={reset} class="px-3 py-1 text-red-500 text-[9px] uppercase font-bold">Reset</button>
                        </div>
                    </div>

                    <button on:click={startProcess} class="w-full bg-white text-black font-bold py-4 rounded-xl hover:bg-zinc-200 transition-all uppercase tracking-widest text-sm shadow-xl">
                        Start
                    </button>
                </div>
            </div>

            <div class="flex flex-col justify-center space-y-4">
                <div class="aspect-video bg-zinc-950 border border-zinc-800 rounded-2xl overflow-hidden shadow-2xl relative">
                    {#if previewImage}
                        <img src={previewImage} alt="Preview" class="w-full h-full object-contain" in:fade />
                    {:else}
                        <div class="absolute inset-0 flex items-center justify-center text-zinc-800 uppercase tracking-widest text-[10px] font-bold">
                            Preview
                        </div>
                    {/if}
                </div>
            </div>
        </div>
    {/if}

    {#if state === 'telemetry'}
        <div class="max-w-3xl mx-auto py-32 space-y-12 text-center" in:fade>
            <div class="space-y-6">
                <h2 class="text-2xl font-bold text-white uppercase tracking-tighter">{currentStatus}</h2>
                <div class="h-1 bg-zinc-900 rounded-full overflow-hidden w-64 mx-auto">
                    <div class="h-full bg-white transition-all duration-300" style="width: {progress}%"></div>
                </div>
                <span class="text-4xl font-bold text-white">{progress}%</span>
            </div>
            <div class="bg-zinc-950 p-6 rounded-2xl border border-zinc-900 h-48 overflow-hidden font-mono text-[10px] text-left opacity-50 shadow-inner">
                {#each logs.slice(-10) as log}
                    <div>{log}</div>
                {/each}
            </div>
        </div>
    {/if}

    {#if state === 'playback'}
        <div class="max-w-[1800px] mx-auto space-y-8" in:fade>
            <div class="flex justify-between items-center border-b border-zinc-900 pb-4">
                <div class="flex gap-6 items-center text-[10px] font-bold uppercase tracking-widest">
                    <button on:click={() => state = 'input'} class="text-zinc-600 hover:text-white">← New</button>
                    <div class="flex items-center gap-3">
                        <span class={showSource ? 'text-white' : 'text-zinc-600'}>Original</span>
                        <button on:click={() => showSource = !showSource} class="w-8 h-4 rounded-full p-1 {showSource ? 'bg-white' : 'bg-zinc-800'} transition-colors">
                            <div class="w-2 h-2 rounded-full bg-black transition-transform {showSource ? 'translate-x-4' : 'translate-x-0'}"></div>
                        </button>
                    </div>
                </div>
                
                <div class="flex gap-2 text-[9px] font-bold">
                    {#each [1, 2, 3] as c}
                        <button on:click={() => gridCols = c} class="px-3 py-1 rounded border {gridCols === c ? 'bg-white text-black' : 'border-zinc-800 text-zinc-600'}">{c}x{c}</button>
                    {/each}
                </div>
            </div>

            <div class="grid gap-6" style="grid-template-columns: repeat({gridCols}, 1fr)">
                {#if showSource}
                    <div class="space-y-2">
                        <span class="text-[9px] uppercase font-bold text-zinc-600 italic">Original</span>
                        <video bind:this={videoElements[0]} on:timeupdate={updateTime} src="/api/download/source_video.mp4" class="w-full bg-zinc-950 rounded-2xl border border-zinc-800 aspect-video" muted loop></video>
                    </div>
                {/if}

                {#each renders as render, i}
                    <div class="space-y-2">
                        <span class="text-[9px] uppercase font-bold text-zinc-400 italic">{render.name}</span>
                        <video bind:this={videoElements[showSource ? i+1 : i]} src={render.src} class="w-full bg-zinc-950 rounded-2xl border border-zinc-800 aspect-video" loop></video>
                    </div>
                {/each}
            </div>

            <div class="fixed bottom-8 left-1/2 -translate-x-1/2 w-full max-w-2xl px-6">
                <div class="bg-zinc-900/90 backdrop-blur border border-zinc-800 p-4 rounded-2xl shadow-2xl flex items-center gap-6">
                    <button on:click={togglePlayback} class="w-10 h-10 bg-white rounded-full flex items-center justify-center flex-shrink-0">
                        {#if isPlaying}
                            <div class="flex gap-1"><div class="w-1 h-3 bg-black"></div><div class="w-1 h-3 bg-black"></div></div>
                        {:else}
                            <div class="ml-1 w-0 h-0 border-y-[6px] border-y-transparent border-l-[10px] border-l-black"></div>
                        {/if}
                    </button>
                    <div class="flex-1">
                        <input type="range" min="0" max={duration || 0} step="0.01" value={currentTime} on:input={seek} class="w-full accent-white" />
                    </div>
                </div>
            </div>
        </div>
    {/if}
</main>

<style>
    :global(body) { margin: 0; background: black; }
    input[type=range] { -webkit-appearance: none; background: transparent; }
    input[type=range]::-webkit-slider-runnable-track { width: 100%; height: 2px; background: #27272a; }
    input[type=range]::-webkit-slider-thumb { -webkit-appearance: none; height: 10px; width: 10px; border-radius: 50%; background: #ffffff; cursor: pointer; margin-top: -4px; }
</style>
