<script>
    import { fade, fly } from 'svelte/transition';
    import { onMount } from 'svelte';

    let url = '';
    let start = '';
    let end = '';
    let state = 'input'; // input, telemetry, playback
    let logs = [];
    let videoSrc = '';
    let taskId = '';

    async function startRender() {
        state = 'telemetry';
        logs = ['Connecting to ULMVS Satellite...'];
        
        try {
            const res = await fetch('/api/render', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ url, start, end })
            });
            const data = await res.json();
            if (data.error) {
                logs = [...logs, `Error: ${data.error}`];
                return;
            }
            taskId = data.task_id;
            connectWebSocket(taskId);
        } catch (e) {
            logs = [...logs, `Error: ${e.message}`];
        }
    }

    function connectWebSocket(id) {
        // In dev, vite proxy handles /ws -> backend:8000
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const ws = new WebSocket(`${protocol}//${window.location.host}/ws/${id}`);
        
        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            logs = [...logs, `> ${data.status}`];
            
            // Auto-scroll logic could go here
            
            if (data.status === 'Done') {
                setTimeout(() => {
                    videoSrc = `/api/download/output_cinematic.mp4`; // Assuming direct download link logic
                    state = 'playback';
                }, 1000);
            }
        };
    }
</script>

<main class="min-h-screen flex flex-col items-center justify-center p-4">
    {#if state === 'input'}
        <div class="w-full max-w-lg space-y-6" in:fade out:fly={{ y: -50, duration: 300 }}>
            <h1 class="text-4xl font-bold text-white text-center tracking-tighter">ULMVS</h1>
            <p class="text-center text-zinc-500 text-sm uppercase tracking-widest">Ultimate Layered Maximum Viable Stack</p>
            
            <div class="bg-zinc-900 border border-zinc-800 p-8 rounded-2xl shadow-2xl">
                <div class="space-y-4">
                    <input bind:value={url} placeholder="YouTube URL" class="w-full bg-black border border-zinc-700 text-white px-4 py-3 rounded-lg focus:outline-none focus:border-white transition-colors" />
                    
                    <div class="flex gap-4">
                        <input bind:value={start} placeholder="Start (00:10)" class="w-1/2 bg-black border border-zinc-700 text-white px-4 py-3 rounded-lg focus:outline-none focus:border-white transition-colors" />
                        <input bind:value={end} placeholder="End (00:20)" class="w-1/2 bg-black border border-zinc-700 text-white px-4 py-3 rounded-lg focus:outline-none focus:border-white transition-colors" />
                    </div>
                    
                    <button on:click={startRender} class="w-full bg-white text-black font-bold py-3 rounded-lg hover:bg-zinc-200 transition-colors uppercase tracking-widest text-sm">
                        Initialize Sequence
                    </button>
                </div>
            </div>
        </div>
    {/if}

    {#if state === 'telemetry'}
        <div class="w-full max-w-2xl font-mono text-xs md:text-sm" in:fade>
            <div class="border-l-2 border-green-500 pl-4 space-y-1">
                {#each logs as log}
                    <div class="text-green-400" in:fly={{ x: 10 }}>{log}</div>
                {/each}
                <div class="animate-pulse text-green-500">_</div>
            </div>
        </div>
    {/if}

    {#if state === 'playback'}
        <div class="w-full max-w-6xl" in:fade={{ duration: 1000 }}>
            <video controls autoplay class="w-full shadow-2xl rounded-lg">
                <source src={videoSrc} type="video/mp4" />
                Your browser does not support the video tag.
            </video>
            <div class="text-center mt-8">
                <button on:click={() => window.location.reload()} class="text-zinc-500 hover:text-white uppercase text-xs tracking-widest">
                    Process Another
                </button>
            </div>
        </div>
    {/if}
</main>
