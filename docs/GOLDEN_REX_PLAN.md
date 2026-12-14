# Golden Rex: the plan

**Status:** a plan. Nothing in it is built. Written 2026-12-13 on the `golden-rex` branch, which starts from the `rex` branch (the published guide). Two outside models reviewed the first draft and this version includes their findings. Section 4.8 was rewritten on 2026-12-14, after that review. See [section 13](#13-review-record).

Every claim is marked by how it is known:

- **Measured** means I ran it, on a MacBook (Apple silicon, macOS 27.2) with Apple `container` 1.2.2, a small test image and Rex server 0.1.0-preview.25. None of it was run on a Mac mini, on `container` 1.7, or with the real image.
- **Docs** means read on 2026-12-13 in the tool's own documentation, source or release notes. For section 4.8 and what belongs to it, on 2026-12-14.
- **Reported** means an outside source says so and nobody here has tried it.
- **Open** means not known. Every open item that the design leans on is a test in [phase 0](#phase-0-prove-it-by-hand).

---

## 1. What this adds

Today the guide gives you one Mac mini where every agent runs as you, in your home folder, with all your keys.

Golden Rex adds three things:

1. **Ready-made, isolated environments.** From the Rex app on your laptop or phone you start a session and pick a repository. An environment starts on the Mac mini with the repository cloned, a new branch checked out and an agent running. It has your tools and your agent settings. It has fixed caps on disk, memory and processors. It cannot reach the Mac's files, the Mac's other services, your home network or another environment.
2. **Agents that can message each other.** A small command, `parley`, built on iroh.
3. **One command on a factory-fresh Mac.** Erase the Mac mini, create the first user, paste one line into Terminal.

The work is mainly Rust, also TypeScript and Python, and Swift for iOS apps. Swift for iOS needs a different kind of environment, because Xcode only runs on macOS.

How fast is "ready"? Starting the environment itself takes seconds. Cloning a large repository and the first build do not. [Section 4.2](#42-environments-and-grx) gives the three separate targets.

---

## 2. The decisions

| Question | Decision | Why | Known how |
|---|---|---|---|
| What isolates Rust, TypeScript and Python work? | Apple's `container` tool, version 1.7 or later. One container per environment, each its own small Linux VM (Virtual Machine, a computer simulated in software). | Starts in seconds, each has its own kernel, free, open source, no account. | Measured on 1.2.2. Open on 1.7 and the Mac mini. |
| How is the network isolated? | One private network per environment, plus firewall rules on the Mac. An environment reaches the public internet and two ports on the Mac. Nothing else. | A separate kernel does not stop an agent connecting to another environment, to Screen Sharing on the Mac or to your router. | Docs for the networks. Open for the firewall. **This is the gate: if it cannot be enforced, the build stops.** |
| How is disk capped? | One fixed-size volume per environment holds everything that changes. The system disk is read-only. | A 1 GiB volume stopped at 1 GiB. | Measured |
| How are memory and processors capped? | Explicit limits per environment, and a total budget that `grx` reserves before it starts anything. | The tool accepts more than the Mac has, and memory an environment has used is not given back until it stops. | Docs |
| What about Swift and iOS? | One clean macOS VM image and one working copy of it, the iOS lab. The lab holds several simulators, one per agent, for one repository at a time. | Apple's licence allows two extra copies of macOS per Mac, so more agents means more simulators, not more VMs. | Docs. Open: simulators inside a VM on Xcode 27. |
| Where does Rex run? | The one Rex server on the Mac, as today. A tab connects into an environment. | No Rex program inside the images, and nothing new to reach from your phone. | Measured (a tab can run a container shell) |
| How does a session start? | An Apple Shortcut that creates a Rex session on the Mac mini running `grx new`. Also a Rex command palette entry, and the plain command. | Rex's built-in New Session button cannot be redefined by a script. | Docs. Open on a real phone. |
| How does code get in and out? | Cloned inside the environment, pushed out as a branch. No folder is shared with the Mac. | A shared folder was 25 times slower for small files here, has an open crash bug, and would let an agent plant a git hook that later runs on the Mac. | Measured, Docs |
| Where do secrets live? | On the Mac. An environment gets a GitHub token that works for its one repository for one hour, renewed from the Mac. | Anything inside an environment can be stolen by an agent that was tricked by text it read. | Docs |
| How do agents message each other? | `parley`: direct iroh 1.x connections to a mailbox ("hub") on the Mac. | iroh 1.x has a stability promise. Its group-chat layer does not, and keeps nothing for an agent that is offline. | Docs |
| How is a fresh Mac set up? | A short shell script installs a pinned mise. mise installs Apple's developer tools and Python. A Python task does the rest from `server.toml`, the file the audit already checks. | A factory Mac has no Python and no git. One file then says what the Mac should look like, for both setting it and checking it. | Docs |
| Which languages? | Python (standard library) for the launcher and setup. TOML (Tom's Obvious Minimal Language, a plain settings-file format) for settings. Rust for `parley`, because iroh is a Rust library. One small Lua file for Rex, and one small extension file for omp, because those tools take nothing else. | The repo's existing rules. | |

---

## 3. How it fits together

```
 laptop or phone (Rex app)
          |
          |  Tailscale
          v
 Mac mini ------------------------------------------------------------------
 |                                                                         |
 |  Rex server                                                             |
 |    session web-fix-login  ---->  [ environment web-fix-login ]          |
 |    session api-refactor   ---->  [ environment api-refactor  ]          |
 |    session ios-checkout   ---->  [ slot in macOS VM ios-lab  ]          |
 |    session ios-search     ---->  [ slot in macOS VM ios-lab  ]          |
 |                                                                         |
 |  grx             the launcher (Python)                                  |
 |  parley hub      the mailbox            <--- iroh ---  each environment |
 |  model gateway   omp's own gateway      <-- requests -  each environment |
 |  secrets         in the Mac's keychain, never copied into an image      |
 |  firewall        rules for every environment network                    |
 |                                                                         |
 |  each environment:  its own private network                             |
 |                     read-only system disk from the golden image         |
 |                     one capped volume for everything that changes       |
 |                     its own limits on memory and processors             |
 ---------------------------------------------------------------------------
```

### What runs where, and what it can reach

| Thing | Runs | Can reach |
|---|---|---|
| Rex server | On the Mac, as you | Everything you can. It is never shared into an environment. |
| `grx` | On the Mac, as you, inside a Rex tab | The container tool, the secrets, Rex |
| `parley` hub | On the Mac, in the background | Its mailbox folder. It accepts only environments that `grx` registered. |
| Model gateway (omp's) | On the Mac, in the background | Your model logins. It hands out none of them. |
| An agent | Inside one environment, as the user `dev` | Its own volume. The public internet. The hub and the gateway. **Not** the Mac's files, the Mac's other ports, your home network, your tailnet or another environment. |
| An agent on iOS work | Inside the macOS VM `ios-lab`, in its own slot, as the VM's one user | The lab's whole disk, **the other slots included**. The public internet. The hub and the gateway. **Not** the Mac's files, the Mac's other ports, your home network, your tailnet or a Linux environment. |

### Words used below

| Word | Meaning here |
|---|---|
| Image | A finished, read-only template of a Linux system. |
| Golden image | The image every Linux environment starts from. Tools and your agent settings are inside. Secrets are not. |
| Container | A running copy of an image. With Apple's tool each one is its own small VM. |
| Volume | A virtual disk of a fixed size that a container attaches. It outlives the container. |
| Environment | One volume, one container on it, one private network and one record, for one repository and branch. |
| Session, tab | A Rex session holds tabs. An environment is a separate computer that a tab connects to. One session per environment. |
| Simulator | Apple's software iPhone or iPad that runs on a Mac. iOS apps are tested in it. |
| Lab | The one working macOS VM, `ios-lab`, where Xcode work happens. |
| Slot | One agent's place in the lab: its own simulator, clone and build folder. |
| Seed | The copy of your agent settings that goes into the golden image. |
| Token | A string that proves who you are to a service. Its scope is what it is allowed to do. |
| Gateway | A program on the Mac that adds your real login to a request, so the login never enters the environment. |
| Hub | The `parley` mailbox on the Mac. |
| Hook | A command an agent program runs at a fixed moment, such as when it finishes a turn. |
| Prompt injection | Text an agent reads (a web page, a file, an issue) that tricks it into doing something you did not ask for. |
| `pf` | The firewall built into macOS. |

---

## 4. The parts

### 4.1 The golden image

An OCI (Open Container Initiative, the standard container image format) image built on the Mac with `container build`. It never leaves the Mac, because your settings are in it.

**Where things live.** A new volume is empty, and mounting it over a folder hides what the image had there. (Measured.) So everything the image provides sits outside the home folder, and everything that changes sits on the volume.

| Path | On | Agent can write | Holds |
|---|---|---|---|
| `/` | Image | No | Debian (pinned by digest, the exact fingerprint of the base image) and system packages: git, a C compiler and linker, clang, `pkg-config`, OpenSSL headers, ripgrep, an SSH (Secure Shell, remote login) client |
| `/usr/local/share/mise` | Image | No | Tools installed with `mise install --system`: Node and pnpm, Python and uv, Swift, the GitHub command line, Claude Code, omp (in mise as `oh-my-pi`), mbx |
| `/opt/golden/home` | Image | No | The template for a new home folder: the seed and the pinned Rust toolchain |
| `/etc/claude-code` | Image | No | Claude Code rules that the agent must not be able to change (its managed settings file) |
| `/home/dev` | The volume | Yes | The clone, Cargo's and rustup's folders, tools a project adds, the pnpm store, the uv cache, agent history, temporary files |
| `/tmp`, `/run`, `/dev/shm` | Memory | Yes, capped small | Short-lived files only |

Why each choice:

- **`mise install --system`** is mise's documented way to share one read-only set of tools while each user can still install more into their own folder. (Docs.)
- **Rust is the exception.** rustup keeps every toolchain in one folder and cannot split a read-only part from a writable part. A project with its own `rust-toolchain.toml` must be able to add one, so the folder lives on the volume and starts as a copy from the template. That copy is one to two gigabytes for each new environment. How long it takes is Open. If it is too slow, `grx` keeps one prepared spare volume ready.
- **Temporary files go on the volume** (`TMPDIR=/home/dev/.tmp`), so they count against the disk cap. Left in a memory-backed `/tmp` they would count against memory, which is never given back.
- **Caches sit next to the code.** pnpm and uv link files from their cache into the project only when both are on the same disk. Otherwise they copy. (Docs.)
- **mbx** is the Rust build wrapper you already use. It keeps compiled work in a cache that prunes itself. It only takes effect when `cargo` runs through mise, so the image makes that the default and `mbx doctor` checks it. Plain Cargo is proven first.
- **Swift** is in the image for Swift packages only. Anything that needs Xcode goes to [4.8](#48-swift-and-ios).

Rules:

- **One tool list for the image:** `golden/mise.toml` with its lock file, installed with `mise install --locked`. The Mac has its own list. They do not need to match, because work happens only inside environments. (Docs. One gap: mise locks only the version of Rust, Go and a few others, with no checksum.)
- **Automatic updates off inside.** The image changes when you rebuild it.
- **Rebuilt when any input changes.** `grx image build` tags the image with a hash of the build file, the tool list and lock, the seed and the `parley` program. Existing environments keep the image they were made from.
- **System packages come only from the image.** The system disk is read-only, so an agent cannot `apt install`. A missing package is added to the build file and the image rebuilt.

### 4.2 Environments and `grx`

`grx` is one Python program, standard library only, with tests that use a stand-in for the `container` command, as `scripts/test_audit.py` does for the audit. Setup links it into `~/.local/bin` and pins Python in mise's global settings, so every Rex tab finds it.

| Command | What it does |
|---|---|
| `grx new [REPO] [--branch NAME] [--profile P] [--agent A] [--ios]` | Creates an environment, clones, branches, starts the agent. With no arguments it shows your repositories as a numbered list. With `--ios` it adds a slot in the iOS lab instead ([4.8](#48-swift-and-ios)). |
| `grx attach NAME` | Connects this tab to an environment, starting it if it is stopped. |
| `grx ls` | One row per environment: repository, branch, state, caps, disk used, last use. |
| `grx stop NAME`, `grx start NAME` | Frees or reclaims its memory. The volume stays. |
| `grx rm NAME` | Deletes it. Refuses while it holds work that exists nowhere else. |
| `grx gc` | Stops environments that are idle, gives freed disk back to the Mac, and lists what can be deleted. |
| `grx sessions` | After a restart: starts the environments that were running and reconnects their Rex sessions. |
| `grx image build`, `grx seed` | Rebuild the golden image and the seed. |
| `grx doctor` | Checks versions, the container service, the firewall rules, the budget and the image age. |

**What an environment is.** A volume, a container on that volume, a private network, and a record in `~/.local/state/grx/`. The record holds a short fixed ID (identifier), the repository, branch, profile, image, the agent's conversation ID, the Rex session ID and whether it should be running. The ID never changes. The name you see, such as `web-fix-login`, is for reading.

**The volume is the environment. The container is disposable.** If the container is gone, `grx start` makes a new one on the same volume.

What `grx new` does, in order:

1. **Reserves memory and disk** from the budget, under a lock, so two taps at once cannot both take the last of the budget, or both create the iOS lab. On any failure the reservation is released.
2. **Creates the network and the volume.**
3. **Prepares the volume once**, in a short-lived container that runs as root: it copies the template home in, gives it to `dev`, and writes a marker file last. A volume without the marker is treated as unfinished and is prepared again.
4. **Starts the long-lived container**: as the user `dev`, all extra privileges dropped, system disk read-only, memory and processor limits set, a process limit set, with a tiny first process that does nothing but stay alive.
5. **Puts a fresh GitHub token in** ([4.6](#46-credentials-and-settings)), **clones the repository** and creates the branch. The default branch name is `grx/<name>`.
6. **Names the Rex session** after the environment, then **becomes the agent**: `grx` replaces itself with `container exec` into the agent, as `dev`, in the repository folder.

Results leave the way they would from any machine: the agent pushes its branch and opens a pull request.

**Rules for tabs and agents:**

- **A Rex tab lives on the Mac mini, not on your phone.** Closing the app or losing signal changes nothing. This is what keeps an agent working while you are away.
- **One agent per environment.** `grx attach` starts the agent if none is running, continuing the conversation in the record. If one is already running, it opens a shell beside it and says so. It never stops a running agent. `grx agent restart NAME` does that, on purpose.
- **Closing the tab itself** may stop the agent or leave it running with no screen. Which one is Open. Either way nothing is lost: the files and the conversation are on the volume, and the next `grx attach` reports what it found.
- **`grx rm` refuses** when there are commits not pushed, changes not committed, files git does not know about, stashes, or branches that exist only there. If it cannot check, it refuses. `--force` overrides.
- **Idle means no work, not no viewer.** An environment with nobody attached may be in the middle of a build. `grx gc` looks at processor use over time before it stops anything.
- **Two commands of the container tool are never run by hand.** `container prune` deletes every stopped container, and a stopped environment is one. `container volume prune` then deletes every volume without a container, which is your work. (Measured: both are in the tool's help.)
- **Every call to the container tool has a time limit.** On macOS 27.0 an Apple networking bug can make the tool hang for good. (Docs: an open issue.)

**"Ready" has three targets**, measured separately in phase 0:

| From | To | What decides it |
|---|---|---|
| Tap | A prompt inside a new environment | Starting the container and preparing the volume |
| Repository chosen | An agent waiting in the right branch, logged in | The clone, and the agent's own first start |
| That | The project's first build finished | The project |

Facts measured so far (all on `container` 1.2.2 with a small image): a new container starts in 1.2 to 2.7 seconds, 7.5 seconds the first time an image is used, and a command in a running container takes about 0.1 seconds. The real image is several gigabytes, so `grx image build` unpacks it once ahead of time.

Two things would otherwise stop a new agent with questions, and the template home answers them in advance: Claude Code's first-run setup, and its question whether to trust the folder. Claude Code also runs no hooks in a folder until it is trusted (Docs), so the template marks the work folder as trusted. The exact settings for this are Open.

### 4.3 The network rule

Each environment's kernel is its own. Its network is not, unless the plan makes it so. With no rules, two test containers reached each other, and a container reached the internet and could be reached from the Mac. (Measured.) An agent could equally reach Screen Sharing on the Mac, your router, or a machine on your tailnet.

**The rule from the first day:** an environment can reach the public internet, the `parley` hub and the model gateway. It cannot reach another environment, any other port on the Mac, your home network or your tailnet.

How it is enforced:

1. **One network per environment.** Apple's docs: networks made with `container network create` "are isolated from one another. A container on one network has no connectivity to containers on other networks." (Docs.)
2. **Firewall rules on the Mac** (`pf`) for every environment network: allow the two ports on the Mac, block the Mac's other ports, block private address ranges, the tailnet range and link-local addresses, for IPv4 and IPv6 (the old and the new internet address formats), and allow the rest. A system service loads them at boot, because macOS does not keep such rules across a restart by itself.
3. **A second layer inside the environment:** the same rules set by root while the volume is prepared. The agent runs as `dev` with no extra privileges and cannot change them.
4. **Checked, not assumed.** `grx doctor` starts a throwaway environment and tries each forbidden connection. The audit runs the same check.

Whether `pf` sees this traffic on macOS 27, and whether Apple's kernel image supports the inside layer, are both Open. **If neither holds, the build stops.** Handing tokens to agents on an open network is the one thing this plan must not do. The fallbacks are in [section 8](#8-considered-and-not-chosen).

One limit to be plain about: with only this rule, a tricked agent can still send what it holds to any address on the public internet. Allowing only named sites is the last phase. Until then the protection is that an environment holds very little.

### 4.4 Caps and the budget

Profiles live in `golden.toml`. The starting values:

| Profile | For | Processors | Memory | Volume |
|---|---|---|---|---|
| `light` | TypeScript, Python | 4 | 8 GiB (gibibytes, each 1.07 GB) | 20 GiB |
| `rust` (default) | Most Rust work | 6 | 16 GiB | 64 GiB |
| `heavy` | Very large Rust crates | 8 | 32 GiB | 120 GiB |

**These numbers are starting guesses.** They come from build history on a Mac, not from Linux inside an environment: an ordinary compiler job stays under 2 GiB, a link reaches 3.8 GiB at the high end, a few crates need 9 to 20 GiB for one compiler job, and one build folder averages about 7 GiB. rust-analyzer (up to about 4.5 GiB on a large project) and the agent (about 0.6 GiB) come on top. Six compiler jobs at once can already pass 16 GiB, so each profile also sets how many jobs Cargo runs. Phase 0 measures a real build and replaces these.

What happens at a cap:

- **Disk:** the write fails with "No space left on device". (Measured.) mbx is told to keep its cache well inside the volume.
- **Memory:** there is no swap (overflow space on disk). The Linux kernel kills a process in that environment, not always the one that went over, and the agent sees `signal: 9, SIGKILL`. The Mac is not affected.
- **Processes:** a limit on processes and open files, set on the container and on every command run in it. Linux counts threads against it, and a Rust build with a language server uses hundreds, so the number is set from a real build. (The flag exists. Open: the number.)

The budget, in `golden.toml`:

| What | Counts |
|---|---|
| Memory | The limit of every **running** environment, a small overhead for each (Reported: about 128 MiB and one extra processor per VM, which is why a 2-processor container showed 3), the iOS lab at its full size while it runs ([4.8](#48-swift-and-ios)), and the image builder while it builds |
| Disk | The volume of every environment that **exists**, stopped ones included, plus images, the macOS VM images and the hub's mailbox |

- `grx new` and `grx start` refuse to pass the budget. The default memory budget is half the Mac's memory. That is a cautious share for a dedicated server and yours to raise.
- Memory an environment has ever used stays taken until it stops, so the budget counts limits, not current use. `grx gc` stops idle environments, least recently used first.
- Disk that is freed inside a volume does not go back to the Mac by itself. `container clean` returns it. (Docs, 1.7.) `grx gc` runs it.
- A hard ceiling under everything: the container tool keeps all its data in one folder. Setup puts that folder on an APFS (Apple File System) volume created with a quota, so images, logs and volumes together cannot pass it. The quota can only be set when the volume is made. What a running environment does when the quota fills first is Open.

A plain consequence: **the Mac's memory decides how many environments run at once.**

| Mac mini memory | Default budget | Runs at once |
|---|---|---|
| 32 GB | 16 GiB | One `rust`, or two `light` |
| 64 GB | 32 GiB | Two `rust`, or the three-slot iOS lab and one `light` |
| 128 GB | 64 GiB | Four `rust` |

Two Rust agents talking to each other need a 64 GB Mac at the default budget, or a larger share on a 32 GB one.

### 4.5 Rex

What Rex gives a script to work with (all Docs):

| Rex feature | Used for |
|---|---|
| Apple Shortcuts actions: create a session on a chosen host, running a command | The one-tap start from a phone or laptop |
| Custom actions in Lua, shown in the command palette and bindable to a key | "Golden Rex: New Environment" inside Rex |
| `rex new`, `rex session rename` and the rest of the `rex` command | Everything `grx` does with sessions |
| Agent status in the tab, from a marker the agent prints | Seeing which environment is waiting for you |
| Events (`rex events`, or a Lua script run with `rex do`) | Phone alerts later. Event handlers do not run from the config file. |

**Starting an environment.** All three ways end in the same `grx new`, in a **new session** on the Mac mini:

| From | How | Known how |
|---|---|---|
| Phone or laptop, one tap | An Apple Shortcut: it asks which repository from a list, then creates a Rex session on the Mac mini, picked by name, running `grx new <repo>`. | Docs (Rex release notes, 5 November 2026). Open on a real phone. |
| Inside Rex | A command palette entry. Its Lua calls `session.create` with one starting tab that runs `grx new`, then shows the new session. | Docs. Not run. |
| Anywhere | `rex -S <server> new <label> -- grx new` | Measured (locally) |

Three details that shape the Lua (Docs):

- It must **create a session**, not add a tab. A tab would land in whatever session is on screen, and `grx` would then rename that session.
- The **Mac app runs an action from the laptop's own config**, and its calls go to the server of the session on screen. So the laptop's copy names the Mac mini outright with `rex.server("<its label>")`.
- The **iPhone app runs the action from the Mac mini's config**, so the file goes on both machines.

The first draft of this plan had a Lua sketch. Both reviewers found it wrong in these ways, so the code waits until it can be run.

**Agent status in the tab.** Rex reads it from a hidden marker in the agent's output (OSC 7501; OSC is Operating System Command, an instruction hidden in terminal output). Claude Code and omp print it. It passes through `container exec` like any other output. (Docs. Open: confirmed inside a container.)

**After a restart of the Rex server or the Mac.** Rex brings back sessions and tabs with the same IDs, and each terminal comes back as a new shell **on the Mac**, not inside the environment. (Docs: release notes for server 1.0.0, which also say scrollback is not restored yet. Rex's docs say "full history". They disagree.) Containers are all stopped after a reboot. (Docs.)

So `grx sessions` reconciles: for each record marked as running, it starts the environment, finds its Rex session by ID, runs `grx attach` in it, and creates a session only if none exists. No duplicates. A tab that has not been reconnected is a shell on the Mac, and its prompt says so.

**What Rex never gets.** The Rex socket (the local connection point of the Rex server) is never shared into an environment. Any connection to it has the server's full power. (Docs.)

**Versions.** Build against the current stable Rex server, 1.0.1 when this was written. The MacBook used for the measurements runs an older preview.

### 4.6 Credentials and settings

The rule: **real secrets stay on the Mac. An environment gets the least that works, for as short as possible.**

| What | Stays on the Mac | The environment gets | Limits |
|---|---|---|---|
| GitHub | The private key of a GitHub App you create once | A token for its one repository | One hour. Contents and pull requests only. |
| omp | Your model logins, held by `omp auth-broker` | Its own client token for `omp auth-gateway` | Only the models and accounts listed for it. The broker itself is never reachable from an environment. |
| Claude Code | See below | See below | |
| Everything else | Stays where it is | Nothing | |

**GitHub.** A GitHub App is installed once on the repositories you choose. After that, any of them works with no further setup, which a hand-made token per repository would not. The Mac mints a token for exactly the environment's repository.

- **Renewal comes from the Mac.** A timer runs `grx renew` every half hour. It mints a new token and writes it into each running environment. git and the GitHub command line inside read it through a credential helper. So a push still works in hour three.
- **Tokens never go on a command line.** They are passed through a file only the user can read, or on standard input.
- **Private dependencies** in other repositories are listed per repository in `golden.toml` and get read-only access.
- **Author name and email** are set from `golden.toml`.

**omp.** `omp auth-gateway` runs on the Mac and adds your login to each request. `grx new` adds one client entry per environment and removes it on `grx rm`. omp's broker, which holds the logins, needs about two minutes to shut down cleanly, so its background service is told to wait that long. (Docs.) The gateway is one of the two ports the firewall allows environments to reach. The same rules keep your home network and your tailnet away from it.

**Claude Code.** This one is not settled, and the choice is yours ([section 11](#11-decisions-that-are-yours)):

| Option | What is inside the environment | Cost of a theft |
|---|---|---|
| A. Through a gateway on the Mac | No Claude login at all | None |
| B. A subscription token from `claude setup-token` | A token that lasts a year and can only run models | Someone uses your subscription until you revoke it |
| C. An API (Application Programming Interface, how a program calls a service) key with a spending cap | A key | At most the cap. You pay per use. |

Option A is the best if it works. Whether Claude Code runs correctly through such a gateway, and whether your subscription's terms allow it, are both Open. Phase 0 tests the first. B and C both work today.

**Where the Mac keeps its secrets.** In the login keychain of the Mac mini's user, put there once during setup. 1Password stays the record: each secret gets its entry there first. A 1Password service account that the Mac reads at run time is possible, but it adds a cloud call to every start and its own token still has to sit on the Mac.

**Never shared into an environment:** your home folder, `~/.ssh`, any SSH agent, the keychain, `~/.claude/.credentials.json`, the Rex socket.

**Your settings (the seed).**

- **They come from a private place you name** in `golden.toml`: a private repository or a folder. A factory-fresh Mac has no `~/.claude`, so the seed cannot come from the Mac itself.
- `grx seed` copies only the paths listed. It refuses links that point outside the source and files that look like secrets, and it prints every hook and script it is about to include so you can read them.
- **Settings that name Mac-only programs or paths will not work on Linux.** Hooks are the usual case. The source can hold a Linux version of a file.
- **Rules you want enforced go in Claude Code's managed settings file**, which is on the read-only system disk. An agent can edit its own settings in its home folder. It cannot edit that file.
- **MCP (Model Context Protocol, the plug that connects an agent to other apps) servers do not come along at first.** Claude Code keeps them in a file that also holds logins. A project's own MCP servers and hooks do run, inside the environment, which is where they belong.
- Each environment gets its own copy. Login files and conversation history are never in the seed.

**Treat a compromised environment as compromised until it is deleted.** Its agent can change its own settings and plant something that runs on the next turn. That reaches nothing outside the environment.

### 4.7 Agent messaging: `parley`

One small Rust program, built in this repo with mbx.

| Part | Runs | Does |
|---|---|---|
| `parley hub` | On the Mac, in the background | Keeps the list of environments, stores every message on disk, hands messages over when an environment connects |
| `parley listen` | In each environment, started with it | Holds one connection to the hub and writes arriving mail into an inbox folder |
| `parley send`, `inbox`, `read`, `reply`, `who` | Run by the agent | Send and read messages |

Design:

- **Transport:** plain iroh 1.x connections with our own protocol name. No public relays and no lookup service: these are switched off on purpose, because iroh's default setup turns both on. (Docs.) Environments are given the hub's address and its public key, and refuse a hub with any other key.
- **Every environment talks only to the hub.** An environment that is stopped gets its mail when it starts. iroh has no store-and-forward of its own. (Docs.)
- **Who sent it** is taken from the connection's key, never from a field in the message. `grx new` registers an environment's key and `grx rm` removes it. The hub refuses unknown keys.
- **Addresses are environment IDs, not keys.** iroh 2.0 is expected soon and changes how keys work. (Docs.) Changing keys then means registering again. Messages and addresses stay.
- **Every message has an ID.** A retry with the same ID is stored once and wakes the receiver once. Messages have a size limit, each mailbox has a quota, and old mail expires, so an agent cannot fill the Mac's disk.
- **Not iroh-gossip.** It is still version 0.x with a breaking change planned, keeps nothing for an offline agent, and drops a message identical to one seen in the last 90 seconds. (Docs.)

**How an agent learns it has mail.**

| When | How | Known how |
|---|---|---|
| At the start and end of every turn | A hook checks the inbox and hands the agent a one-line notice. The agent then runs `parley read`. | Docs. The dependable path. |
| While idle, Claude Code | `parley listen` posts into the session's inbox socket, which Claude Code documents for scripts. If that fails: a background hook with `asyncRewake` and a long time limit (the default limit is 600 seconds). If that fails: a plugin monitor, an experimental feature. | Docs for each. Open which works after an hour idle. |
| While idle, omp | A small extension that starts a turn when mail arrives. | Docs. Open. |

If no idle path works for an agent, that agent gets its mail at its next turn, and the plan says so instead of pretending otherwise. Typing into the agent's terminal is not used: one project that tried it queued over a hundred copies of a single nudge.

Safety rules:

- **A message from another agent is untrusted text.** It is always labelled as coming from an agent, never from you, and it cannot approve anything. The label is a warning to the reader, not a lock: what truly limits a tricked agent is what its environment holds and can reach.
- **Rate limits per sender and a cap on reply chains.** Agent loops are the most reported failure, and agents talking to agents use many times the tokens of a chat.
- **No secrets in messages.**

Two notes:

- **On one Mac, iroh is more than the job needs.** It earns its place when an agent on your laptop or a second machine joins, and it gives every environment a key identity. It is here because you asked for it and that growth is likely.
- **If iroh cannot connect an environment to the Mac reliably** (an open iroh bug reports trouble on Macs with many virtual networks), the fallback is iroh through a relay run on the Mac itself. It stays iroh.

### 4.8 Swift and iOS

A Linux container cannot build an iOS app. Xcode runs only on macOS, and Apple's licence forbids using its SDK (Software Development Kit) anywhere else. That also covers Rust built for Apple devices.

- **Swift packages** (build, test, format, lint) run in the ordinary Linux environments.
- **Xcode work** runs in a macOS VM made with Tart (now maintained by OpenAI, free for internal use).

**One lab, several simulators.** There are two copies of macOS: one clean image, `ios-base`, that never does work, and one working copy, `ios-lab`, cloned from it. A clone is instant and takes disk only as it changes. (Docs.) The lab holds several **slots**, one per agent, so several agents can each test a different feature of the same app at the same time. Each slot has its own simulator, Apple's software iPhone that runs on a Mac.

**Why not one VM per feature.** Apple's licence allows "up to two additional copies or instances" of macOS on a Mac, and its virtualization layer refuses a third running macOS VM. (Reported.) Tart sits on that layer. So does Lume, the VM tool of the Cua project, and Cua's guide says it plainly: "macOS runs at most two virtual machines at a time on one Mac". (Docs.) More agents therefore means more simulators, not more VMs. Whether an image that is stored and never started counts as a copy is a legal question I cannot settle. It is in [section 11](#11-decisions-that-are-yours).

A slot is one agent's place in the lab:

| A slot has | Why |
|---|---|
| Its own simulator, a copy of a prepared one, always named by its ID | Two agents on one simulator collide: both builds pass and the wrong app is on screen. (Reported: one tool vendor's test.) |
| Its own clone of the repository, on its own branch | The same as a Linux environment. |
| Its own build folder, inside the slot's folder | No build is shared by accident, and a slot can be deleted whole. |
| Its own Rex session and its own `parley` address | So you and other agents can reach that one agent. Inside a lab an address is a label, not proof (below). |

What the lab is, and what it is not:

- **The lab is the wall. A slot is not.** Every slot runs as the VM's one user. An agent in one slot can read another slot's code and its `parley` key, and one careless use of `simctl`, Apple's simulator command (`simctl shutdown all`, `simctl erase all`), stops or wipes every slot's simulator. Slots prevent the common accident, two agents on one simulator. They do not contain a misbehaving agent. The VM still keeps all of them away from the Mac and from every Linux environment.
- **So the hub treats a lab as one sender.** One slot could send mail under another slot's address. The limits in [4.7](#47-agent-messaging-parley) therefore count the whole lab together, and a message from a lab is trusted as coming from that lab, not from one slot in it.
- **So a lab serves one repository at a time.** All its slots work on the same app. It holds one GitHub token, for that repository, and one gateway login, both handled from the Mac like any environment's ([4.6](#46-credentials-and-settings)). `grx new --ios` refuses a slot for a second repository while the lab is in use.
- **A lab is fresh for each batch of work, not for each slot.** The first `grx new --ios <repo>` clones `ios-base` and starts the lab. Each later one adds a slot, which gets a new simulator and a new clone and nothing else new: the agent's settings, the shared package caches and whatever an earlier slot left in the lab are still there. Removing the last slot deletes the lab, after the same unsaved-work checks as `grx rm`. The next batch starts from a clean copy.
- **Each agent is given its simulator's ID** and told never to use the names `booted` or `all`. With several simulators running, `booted` means any one of them. (Docs.)

The `grx` commands, for a slot:

| Command | In the lab |
|---|---|
| `grx new --ios REPO` | Adds a slot. The first one creates the lab, under the same lock as any `grx new`. |
| `grx attach NAME` | Connects this tab to the slot's agent, starting the lab and the slot's simulator if they are stopped. |
| `grx stop NAME`, `grx start NAME` | Stop or start one slot's agent and simulator. The lab's memory goes back to the Mac only when its last running slot stops, which stops the lab. `grx gc` follows the same rule. |
| `grx rm NAME` | Ends that slot's SSH session and every process started from it, deletes its simulator by ID, then deletes its folder. The other slots keep running. Whether anything of a slot's can outlive its SSH session is Open. |
| `grx sessions` | After a restart: starts the lab, waits for SSH, starts each slot's simulator and reconnects each slot's Rex session. |

| | Linux environment | The iOS lab | A slot in the lab |
|---|---|---|---|
| How many at once | As many as the budget allows | **One** | As many as the lab was sized for. Three to start. |
| Kept apart from | Everything but its own volume | The Mac and every Linux environment | The Mac. **Not** the other slots. |
| Fresh | For each task | For each batch of work on one app | A new simulator copy and a new clone. Nothing else. |
| Start | Seconds | About 30 seconds (Reported) | Open |
| Disk | 20 to 120 GiB | About 140 GiB | Its clone, its build folder and its simulator's data. Sizes are Open. |

**Sizing the lab.** A VM's memory and processors are set before it starts, so the lab's size is fixed in `golden.toml`, and the whole lab counts against the budget while it runs ([4.4](#44-caps-and-the-budget)).

| Slots | Processors | Memory |
|---|---|---|
| 1 | 4 | 8 GiB |
| 3 (the starting value) | 8 | 20 GiB |

**These are guesses:** 8 GiB for the first slot and 6 GiB for each further one. They rest on two outside figures. Cua's own check of its iOS image gives the VM 8 GB for one simulator, a build and a test run of a small app. (Docs. That is what Cua uses, not a measured minimum.) The author of a simulator-trimming tool measured an untrimmed simulator at 4.0 GB. (Reported.) Building a real app in three slots at once may need far more. Phase 0 measures it.

How an agent sees and taps the app:

- **AXe**, a command-line tool that reads the screen as a list of controls, taps, types, swipes and takes screenshots. Every AXe command must name the simulator by its ID. On Xcode 27 it works through Device Hub and does not need the Simulator app. (Docs: AXe 2.3.0, which was checked on an Xcode 27 beta.) It is installed in `ios-base` at a pinned version. Its instructions offer only Homebrew. Installing it with mise is Open.
- **XCUITest**, Apple's own screen tests, for every check worth keeping. Any agent can rerun them: `xcodebuild test` with the slot's simulator ID as the destination and the slot's build folder.
- **Xcode's own parallel testing is switched off in the lab** at first. It makes extra simulator copies of its own, outside the slot count. (Reported.)
- **The aim is simulators with no window.** Whether Device Hub then has to be open in the lab's desktop session is Open. To see a simulator, ask the agent for a screenshot. A live view of the lab's screen is Open.

**Where Cua fits.** Its VM tool cannot add VMs (above). Its ready-made iOS image is the other route to try if this recipe fails in phase 0, and it has real costs. Its screen driver suits a Mac app with one agent in the lab, not several simulators. The reasons are in [section 8](#8-considered-and-not-chosen).

**A Mac app** has no simulator. It runs on the lab's one desktop, which takes one agent at a time.

**The least proven part of this plan.** Simulators with no window, driven over SSH, inside a VM, on Xcode 27: I found nobody who has run that combination. The nearest thing is Cua's check script, which does it on Xcode 26.6 in a macOS 26 guest with a logged-in desktop. Xcode 27 no longer ships the Simulator app. Device Hub replaces it. (Measured: the Xcode 27.2 bundle on the MacBook.) How fast a simulator's screen responds inside a VM is also unmeasured. These are the first tests of [phase 0 E](#phase-0-prove-it-by-hand).

Details:

- **Built without clicks:** macOS 27 can create the user and turn on automatic login and Remote Login when a VM first starts. Xcode is downloaded on the Mac and installed inside from the command line. (Docs. Host and guest must both be macOS 27.)
- **The recipe also prepares the simulator:** it creates the one that every slot copies, starts it once so later starts are quicker, and builds the simulator's shared library cache. Without that cache a simulator is reported to use about ten times the memory. (Reported.)
- **`grx` connects over SSH with a key made for that VM.** Tart's own `tart exec` needs an extra agent program inside the guest, which also shares the clipboard with the Mac.
- **No signing keys in an agent's VM.** Simulator work needs none. Builds for a real device or the App Store are yours to run, outside this plan.
- **Code is cloned onto the VM's own disk.** Shared folders have open crash bugs on macOS 27. (Reported.)
- **`grx` keeps its own record of the VM** and does not poll Tart for status. On macOS 27 a status call leaks system resources until disk commands hang. (Docs: an open Tart issue.)
- **The Mac needs** an unlocked login keychain, which automatic login provides, and one Local Network permission click. (Reported.)
- The same network rule applies to the VM.

### 4.9 Setting up a factory-fresh Mac

What you do:

1. **Erase the Mac** and go through first setup. Create a local account. Decline FileVault if it is offered.
2. **Install pending macOS updates.** Screen Sharing had a serious flaw, fixed in macOS 14.8.9, 15.7.9, 26.6.1 and 27.0.
3. **Paste one line into Terminal:**

   ```bash
   mkdir -p ~/mac-mini-headless-server && curl -fsSL https://github.com/<owner>/mac-mini-headless-server/archive/refs/tags/<version>.tar.gz | tar -xz --strip-components 1 -C ~/mac-mini-headless-server && bash ~/mac-mini-headless-server/setup.sh
   ```

   It fetches a numbered release, which cannot change after you have read it. A branch can. From AirDrop or a USB stick, copy the folder to `~/mac-mini-headless-server` first, then run `bash setup.sh` in it. Do not double-click the script: macOS blocks that.

**`setup.sh`** is the only shell script: about 20 lines for the bash that ships with macOS, because a factory Mac has no Python and no git. Both are stand-ins that open an install dialog. (Docs, Measured.)

1. Moves into its own folder.
2. Installs mise at a pinned version and calls it by its full path, since `~/.local/bin` is not on the path yet.
3. Runs `mise bootstrap macos command-line-tools apply`, which installs Apple's Command Line Tools with no dialog. (Docs, mise 2026.11.16 or later. Open on macOS 27. Fallback: `xcode-select --install`.)
4. Runs `mise install`, which brings the pinned Python.
5. Runs `mise run setup`.

**`mise run setup`** is Python. It reads `server.toml`, the same file the audit checks, so one file says what the Mac should look like for both. It:

- **Shows what it will change and asks first** before the two choices that lower security: FileVault off and automatic login.
- Makes bash the login shell and writes the two startup files, exactly as step 1 of the guide does today.
- Applies the power and update settings.
- Turns FileVault off, waits until that is finished, then turns automatic login on.
- Installs the Tailscale app, Rex and Apple `container` from their makers' own signed installers. Versions and checksums are written in `server.toml` where the maker publishes a numbered download. Rex offers only a "latest" download, so setup records which version it got. Apple `container` is the one command line tool here that mise does not install, and the guide's list of exceptions gains it.
- Starts the container service once, which installs its Linux kernel, and creates the quota volume for its data.
- **Walks you through every step that stays manual**, in the guide's order. For each it opens the right settings pane, says what to click, waits and checks.
- Ends with the audit and the reboot test.

**Steps that stay manual.** These are the manual steps of today's guide. None goes away.

| Where | Steps |
|---|---|
| Tailscale app | Approve its network extension and VPN (Virtual Private Network) setting. Sign in. Launch at login. Install its command, which the app calls CLI (Command Line Interface) integration. |
| Tailscale admin console | Name the Mac. Turn off key expiry for the Mac and for its Rex device. Turn on MagicDNS and HTTPS certificates. On a shared tailnet, apply the access rules before Screen Sharing goes on. |
| Rex | Open at login. Sign its built-in Tailscale in and serve over it. Limit access to your account. Turn off automatic installs. Pair the laptop and the phone. |
| macOS | Full Disk Access for Rex Server. Screen Sharing on, limited to your user. |
| Accounts | Sign omp in to your models on the Mac. Create the GitHub App. Put the secrets in the keychain. |
| Phone | Install the Shortcut. |

Tailscale could be signed in by script with an auth key, and key expiry turned off through its API. That puts more secrets on a machine that is not set up yet, so doing these by hand is the safer choice here.

Running `setup.sh` again is safe: each part checks before it changes anything.

The background services (the container service at login, the firewall rules at boot, the hub, the token timer) are added to setup by the phase that builds each one. Setup never installs a service whose program does not exist yet.

### 4.10 Keeping it healthy

- **Idle environments are stopped**, because that is the only way their memory comes back.
- **`grx gc` is the only cleaner.** It returns freed disk to the Mac, removes old images, and deletes only the environments you confirm.
- **Nothing updates on its own.** Apple `container`, Rex, mise, iroh and the image contents are pinned. All of them release often, so `grx doctor` shows how far behind each one is.
- **The audit grows with the system.** It checks the firewall rules, the quota volume and the services, and it fails loudly when a section of `server.toml` it expects is missing.
- **A watchdog reports and does not act.** It checks disk, memory and environments with no session, and tells you. Deleting stays your decision.
- **Phone alerts** when an agent is waiting: Rex has no push notifications yet. A small script that follows Rex's events can call a push service. Last phase.

---

## 5. The settings files

Each setting has one home.

| File | Holds | Read by |
|---|---|---|
| `server.toml` | Choices about the Mac itself: FileVault, power, updates, sharing, Rex, and the versions of the three apps. It stays where it is. | Setup, which applies it. The audit, which checks it. |
| `mise.toml` | The Mac's own tools, pinned, and the task names | mise |
| `golden.toml` | Environments: budget, profiles, the iOS lab, repositories, seed source, where secrets are | `grx` |
| `golden/mise.toml` | The tools inside the golden image, pinned | mise, while the image is built |

`golden.toml`, with numbers for a 64 GB Mac mini:

```toml
# How Golden Rex runs on this Mac.

[budget]               # for everything together. See section 4.4 for what counts.
memory_gib = 32        # default: half the Mac's memory
disk_gib = 600

[profiles.light]       # TypeScript, Python
cpus = 4
memory_gib = 8
disk_gib = 20
build_jobs = 4

[profiles.rust]        # the default
cpus = 6
memory_gib = 16
disk_gib = 64
build_jobs = 4

[profiles.heavy]       # very large Rust crates
cpus = 8
memory_gib = 32
disk_gib = 120
build_jobs = 4

[ios]                  # the iOS lab. See section 4.8. Guesses until phase 0 measures them.
slots = 3              # simulators, one per agent
cpus = 8
memory_gib = 20        # 8 for the first slot, 6 for each further one
disk_gib = 140

[defaults]
profile = "rust"
agent = "claude"       # claude, omp or shell
idle_stop_hours = 12

[git]
name = "<your name>"
email = "<the address your commits should carry>"

[repos.web]            # a short name for the picker
url = "github.com/<owner>/<repo>"
# also_read = ["github.com/<owner>/<private-dependency>"]

[seed]                 # where your agent settings come from, and which of them to carry
source = "<a private repository or a folder>"
claude = ["CLAUDE.md", "settings.json", "rules", "skills", "agents", "commands"]
omp = ["config.yml", "models.yml", "rules", "skills", "agents", "extensions"]

[secrets]              # names of keychain items. No secret is written here.
github_app_key = "golden-rex-github-app"
```

---

## 6. Build order

The order follows one idea: **prove each thing by hand before writing the program that automates it.**

### Phase 0. Prove it by hand

No launcher yet. Typed commands on a real Mac mini that was set up with today's guide, plus Apple `container` 1.7.

**A. The boundaries. This is the gate.**

| Test | If it fails |
|---|---|
| After a cold reboot with nobody at the screen, the container service comes up from a login service, and a stopped container starts. | Try Lima, then Docker Sandboxes ([section 8](#8-considered-and-not-chosen)). |
| Two environments on separate networks cannot reach each other. | Stop. |
| With the firewall rules loaded, an environment cannot reach the Mac's Screen Sharing or any port but the two allowed, the home network or the tailnet. IPv4 and IPv6. Again after a reboot, and with a Tailscale exit node switched on and off. | Try the rules inside the environment. If neither holds: **stop**, and compare Docker Sandboxes, which has a network policy built in. |
| A volume stops at its size. The quota volume under it fills first: what do running environments do? | Size the quota above the sum of all volumes. |
| A process limit stops a fork bomb without breaking a real build. | Tune the number. |

**B. One complete environment.**

| Test | If it fails |
|---|---|
| Build the real image. As `dev`, on a new volume, with a read-only system disk: Cargo builds and tests a real project, then the same through mbx. A project with its own `mise.toml` and `rust-toolchain.toml` gets its tools. `pnpm install`, `uv sync` and `swift build` work. | Change the layout in 4.1. This is the test most likely to change the design. |
| Clone a private repository with a minted token. Push after the token was renewed. Push a large change. | Fix the credential helper. |
| Claude Code and omp start with no questions and reach their models: omp through the gateway, Claude Code through each of options A, B and C. | Pick among the options that worked. |
| Peak memory and time of a real build at the `rust` profile. | Change the profile numbers. |

**C. The experience.**

| Test | If it fails |
|---|---|
| From an iPhone on mobile data: the Shortcut creates a session on the Mac mini and ends at an agent prompt. Time each of the three targets, cold and warm. | Keep a prepared spare volume. Keep a mirror of your repositories on the Mac to clone from. |
| The palette action creates a new session on the Mac mini from the laptop and from the phone, and shows it. | Use the Shortcut on both. |
| The tab shows the agent's status. | The tab still works. Status is lost. |
| Close a tab and wait more than ten minutes (Rex can keep a closed tab's program alive for up to 600 seconds so the close can be undone). Is the agent still running? | Either answer is handled. It decides the wording of `grx attach`. |
| Restart the Rex server, then reboot the Mac. Does `grx sessions` bring every environment back into its own session, with no duplicates? | Fix the reconcile step. |

**D. Messaging.**

| Test | If it fails |
|---|---|
| Two iroh endpoints, one in an environment and one on the Mac, connect with relays off and stay connected for a day, with the final firewall rules loaded. | iroh through a relay on the Mac. |
| A Claude Code agent that has been idle for an hour acts on a message, once. Try the three ways in 4.7 in order. Same for omp. Also: mail before the first prompt, during a turn, after a restart. | That agent gets mail at its next turn only. |

**E. The macOS VM.**

| Test | If it fails |
|---|---|
| Build `ios-base` from the recipe, with a macOS 27 guest and Xcode 27. Clone it to `ios-lab`, start it with no window and connect over SSH. Time it. Check the network rule holds for the VM. | iOS work waits. It never moves onto the Mac itself, which would give up isolation. Cua's ready-made image is the other route to try, at the costs listed in [section 8](#8-considered-and-not-chosen). |
| One simulator with no window, over SSH: start it, build and install a sample app, run its tests, take a screenshot, and have AXe read the screen and tap a button. | Keep Device Hub open in the lab's desktop session and try again. If that fails too, screen testing waits for a combination somebody has proven. The only one I found is Cua's, Xcode 26.6 in a macOS 26 guest, and this plan has no recipe for it. |
| Three slots at once: three copies of the prepared simulator, three clones, three build folders. Three agents each build, install and drive a different screen at the same moment. Does any slot ever show another slot's app? | Fix how the simulator ID and the build folder are handed to each agent. |
| Measure during that run: memory of each simulator, peak memory and time of three builds at once, and how long a tap takes to show on screen. | Change the numbers in 4.8. Lower `slots`. Let one slot build at a time. Try trimmed simulators ([section 8](#8-considered-and-not-chosen)). |

### Phase 1. Linux environments

The golden image, `golden.toml`, the network rule and its services, and `grx new`, `attach`, `ls`, `stop`, `start`, `rm`, `gc`, `doctor`.

**Done when:** `mise run test` passes, and on the Mac: `grx new <repo>` ends in a shell inside a clone on a new branch. Filling the volume fails with "No space left". A process over its memory limit is killed while the Mac stays up. One environment too many is refused, also when two are started at the same moment. `grx rm` refuses each kind of unsaved work. `grx doctor`'s forbidden connections all fail.

### Phase 2. Credentials and the seed

The GitHub App and `grx renew`, the omp gateway clients, the chosen Claude Code option, `grx seed`.

**Done when:** an environment can use Claude Code and omp, and can push to its repository three hours after it started. It cannot read or push to another repository. A search of the image and of a running environment finds no secret except the ones in the table in 4.6.

### Phase 3. Rex

The Shortcut, the palette action, session naming, `grx sessions`.

**Done when:** from the phone, one tap and one choice ends in an agent tab in its own session. After a reboot, `grx sessions` brings everything back.

### Phase 4. `parley`

The hub, the listener, the commands, the hooks for Claude Code and the extension for omp.

**Done when:** an agent in one environment sends a message and an agent in another acts on it. A message to a stopped environment arrives when it starts. An unknown key is refused. A retried message arrives once. A deliberate reply loop is cut off. A flood of large messages is refused.

### Phase 5. Swift and iOS

The Tart recipe, `grx new --ios`, slots, the lab's place in the budget.

**Done when:** three agents in three slots of `ios-lab` each build a sample app and test a different feature in their own simulator at the same time, with nobody touching the Mac. A fourth slot is refused while `slots = 3`. A slot for a second repository is refused while the lab is in use. One slot is removed in the middle of a build while the other two keep building. After a reboot of the Mac, `grx sessions` brings the lab and its slots back. After the last slot is removed, the next lab starts from a clean copy.

### Phase 6. One-command setup and the new guide

`setup.sh`, `mise run setup`, the audit extended to everything above, and the guide rewritten around them. The part that automates today's guide does not depend on the earlier phases and can be built at any time.

**Done when:** on an erased Mac mini, the one line plus the listed manual steps ends with an audit that shows no ❌, the reboot test passes, and a second run changes nothing.

### Phase 7. Hardening

Outgoing connections limited to named sites, the watchdog, phone alerts.

**Done when:** an environment cannot connect to an address that is not on its list.

---

## 7. What was measured, and what was not

Measured on the MacBook on 2026-12-13, with `container` 1.2.2 and a small test image:

| Test | Result |
|---|---|
| Start a fresh container | 1.2 to 2.7 s (first use of an image: 7.5 s) |
| Run a command in a running container | 0.07 to 0.12 s |
| Volume created at 1 GiB, then 2 GiB written | Stopped at 992 MiB |
| System disk of a container | 504 GiB, not capped. Read-only mode works. |
| Memory limit of 1 GiB | The container sees 1.1 GiB |
| Processor limit of 2 | The container sees 3 |
| New volume mounted over a folder that has files in the image | Empty. Not pre-filled. |
| One volume in two containers at once | Refused |
| 5,000 small files written: volume against a shared Mac folder | 0.13 s against 3.4 s |
| Files written to a shared folder | Owned by the Mac user, whoever wrote them |
| Two containers reaching each other, over TCP and UDP (the internet's two basic ways to send data) | Works by address. So isolation needs the network rule. |
| Internet from a container | Works |
| A Rex session whose tab runs a container shell | Works. Typing and reading the screen work. |
| Ending that Rex session | The container kept running. Whether a program started with `container exec` survives is Open. |
| Rex variables inside the container | None, as intended |
| The same on OrbStack's Docker: disk cap per container | Refused. The disk is one shared pool. |

Measured on the MacBook on 2026-12-14: Xcode 27.2 (build 27B52) carries Device Hub in its bundle and no Simulator app, and `simctl` still answers.

Two tests were attempted on the MacBook and stopped by its permission checks, so they have run nowhere: a real Rust build in a capped container, and iroh between two containers.

Not verified by anyone here: everything about `container` 1.7.1, everything on a real headless Mac mini, every Rex feature newer than server preview 25 or on an iPhone, the firewall rules, everything about a macOS VM and the simulators inside one, and all code and TOML in this plan, which are sketches.

---

## 8. Considered and not chosen

| Option | Why not, for now |
|---|---|
| **Docker Sandboxes (`sbx`)** | The closest ready-made product: a small VM per sandbox, and a proxy and network policy on the host, which is the hardest part of this plan. It needs a Docker account, is closed source, has no ready-made omp setup that I found, does not carry your Claude settings in, turns outgoing UDP off by default, which iroh needs (Reported), and has open macOS bugs. **A fallback, and the comparison to make if the network rule cannot be enforced.** |
| **Lima** | A full Linux VM per environment, with caps on disk, memory and processors and a documented way to start at boot. Slower to start, about 30 seconds (Reported), and it shares your home folder by default, which would have to be turned off. **The other fallback.** |
| A Rex server inside each environment | Agents would resume natively after restarts. Each environment would need its own address your phone can reach, and the Rex program inside the image, whose licence terms are not published yet. |
| OrbStack or Docker Desktop containers | All containers share one Linux kernel, and neither can cap disk per container on a Mac. (Measured for OrbStack.) |
| Apple's `container machine` | By default it shares your home folder read-write, forwards your SSH agent and gives full privileges. |
| Sharing the repository folder from the Mac | Slow, an open bug that has crashed Macs running several agent containers, and a path for git hooks onto the Mac. |
| One shared build cache for all environments | mbx's shared cache assumes one kernel, and sccache's docs say concurrent servers on one cache will race. mbx has a network cache server its authors call experimental. A later experiment. |
| A proxy that adds the GitHub token on the Mac (`fnox proxy`) | It accepts only programs on the same machine, cannot take uploads sent in chunks, and caps a request at 10 MiB by default. git pushes use chunks. (Docs.) |
| A hand-made GitHub token per repository | Every new repository would need a new token made by hand. |
| A GitHub token minted once when the environment starts | It expires after an hour and the environment lives for days. |
| mise's own `bootstrap` sections for power settings and host checks | They work (Docs), but they would put the Mac's settings in two files, and its host check stops the run on a fresh Mac before FileVault and automatic login can be changed. Its Command Line Tools command is used. |
| A Rex resume rule that restarts `grx attach` after a restart | `grx` replaces itself with the container command, Rex does not save a program that runs under another program, and it would store the command line in plain text. `grx sessions` is the one way back. |
| Two long-lived macOS VMs, reused | One task inherits what the last one left. |
| One macOS VM per feature under test | Two running macOS VMs is the ceiling for every tool, and one of the two copies is the clean image. That is one feature at a time. |
| Simulators on the Mac itself, with no VM | No ceiling, and no isolation: every agent would run as you. |
| **Lume**, Cua's VM tool, in place of Tart | Same Apple layer, so no extra VMs. It adds an open-source licence and a control API. It has no ready setup for a macOS 27 guest, and runs commands in the guest over SSH only. (Docs.) A user reports that on macOS 27 its automatic setup fails when started from a terminal multiplexer and then deletes the VM, in an issue that is still open. (Reported.) |
| **Cua's ready-made iOS VM** (`cua sandbox create macos --tier dev`) | Xcode, a simulator and the screen-control permissions set up for you, about 27 GB. Its recipe pins Xcode 26.6 on a macOS 26 guest, but Cua's own list of images says that one is not published yet. Built on your Mac instead, it copies your Mac's Xcode into a macOS 26 guest. It runs on Lume, not Tart. It keeps a base image, the developer image and the running copy, which looks like three copies under the strict reading of Apple's licence. The service Cua runs inside each such VM is source-available, not open source. (Docs, except the count of copies, which is my reading.) **The other route to try if the Tart recipe fails in phase 0, not a drop-in replacement.** |
| Cua Driver for tapping in simulators | It lets an agent see and click a Mac app's window in the background. Its docs say "Keep one controller per shared desktop". It refuses background typing into the simulator, and taps and swipes there are undocumented. (Docs.) It suits a Mac app with one agent in the lab. |
| MobileBuildMCP, an MCP server for Xcode builds and simulators | It drives the screen through a bundled AXe, and its no-window mode is off by default. (Docs.) The plan carries no MCP servers at first, and AXe alone covers the need. |
| A private set of simulators for each slot (`simctl --set`) | Apple's newer device tool and Device Hub see only the default set, and two AXe commands refuse any other. (Docs: AXe's notes.) Slots copy a simulator inside the default set. |
| A separate macOS user for each slot | A real wall between slots, because each user gets its own simulator service. Whether each user then needs its own logged-in desktop is Open, and I found nobody who has tried it. For later, if slots must not trust each other. |
| Trimmed simulators (`simslim`) | Its author reports 0.9 GB for a trimmed simulator against 4.0 GB, and twelve on a 16 GB Mac. (Reported.) It switches off parts of the simulated system, which may be the parts under test. An experiment if memory is the limit. |
| Cua's Linux desktops, for testing a web app on screen | Each agent gets its own Linux desktop with a browser, and no macOS VM is used. They need Docker or Podman beside Apple `container`. (Docs.) A browser test tool inside a Linux environment may do the same with neither. Open. |
| macOS's own sandbox, or Claude Code's sandbox mode | They limit files and network but cap no memory, processors or disk, and Claude Code's docs say its sandbox is not a security boundary. Fine as an extra layer inside an environment. |
| iroh-gossip, or `dumbpipe` alone | Gossip: see 4.7. `dumbpipe`: one-to-one, serves a single connection and exits. |
| `reason-network` | Agent messaging over iroh already built, but through MCP, with an account and usage reports by default, and no omp support listed. |
| Claude Code's built-in messaging between sessions | It reaches another machine only through Remote Control, which a setup-token login cannot use, and its docs say a session in a container and one on the host cannot reach each other. Its inbox socket is used, inside one environment. |
| A plain local socket in place of iroh | It does not cross from the Mac into a VM, and you asked for iroh. |
| Replacing the login shell so the New Session button starts an environment | It would change every terminal on the Mac, including the ones you need for repairs. |
| Installing Apple `container` through mise | Its background service would point at a folder named after the version, which goes stale on every upgrade. Untested either way. |
| The open-source `tailscaled` in place of the Tailscale app | It starts before login, but it cannot use exit nodes and has no automatic updates. Rex needs a logged-in user anyway. |

---

## 9. What other people do

Rex reached version 1.0 on 2026-12-03 and is closed source, yet more than 100 public add-ons exist. Nobody has published Rex with Apple `container`, or Rex with iroh.

| Project | What it shows |
|---|---|
| `timche/mac-mini` | A headless Mac mini where every Claude Code session is a Rex terminal, set up by a script that can be re-run, with a watchdog. |
| `aws-samples/sample-eks-nitro-sandbox` | A Rex server inside each isolated box, all tools from one `mise.toml`, credentials outside the box behind a gateway. |
| `dirien/rex-sandbox-kit` | Rex opening Docker Sandboxes: a new tab starts Claude Code inside the sandbox. |
| `vercel-labs/rex-tinyarms` | One session per git worktree, with a warm spare kept ready. |
| `53able/sandbox-nap` | Apple `container` with a memory budget: idle sandboxes are stopped, least recently used first. |
| `cburkhal/sandcastle` | Notes on Apple `container` 1.7.1 for agents: clone in, fetch out. Volumes start owned by root. |
| `trycua/cua` | A ready-made macOS VM for iOS work, and a check script that builds an app, runs its tests and takes a simulator screenshot over SSH with no window. On Xcode 26.6. |
| `MobAI-App/simslim` | Twelve trimmed simulators on a 16 GB Mac, each driven by its own agent. Its author's report. |
| Flowdeck and Bitrig (commercial) | Several agents on one iOS app. Both give each agent its own copy of the code and its own build folder. One gives each its own simulator. The other hands simulators out from a pool. |

Three lessons repeat across these and across reports from people who ran agent servers for weeks:

- **Runaway agents are the main failure.** One report had a single session with 1,311 processes and 60 GB.
- **Keep keys out of the box.**
- **Build the image ahead of time.** Fast starts come from a finished image.

---

## 10. Corrections owed to the published guide

Found during this work. They belong on the `rex` branch whether or not Golden Rex is built.

1. **Power cuts on newer Mac minis.** A 2024 or later Mac mini on macOS 26.5 or later has a second setting, `autorestartatconnect`. The guide sets only `autorestart`. Set both where the Mac lists the new one. Apple suggests leaving the power out for about 30 seconds when testing. The guide says ten. (Docs: Apple support article 125517.)
2. **Background security updates.** The guide is right that they do not restart the Mac. It should add that some take effect only after the next restart.
3. **Screen Sharing on an old build.** A Mac on macOS older than 14.8.9, 15.7.9, 26.6.1 or 27.0, whichever line it is on, must be updated before Screen Sharing goes on. (Docs: CVE-2026-65400. CVE is Common Vulnerabilities and Exposures, the public numbering of security flaws. This one is on the United States government's list of flaws under attack.)
4. **"Comes back with its history."** Step 11 says every tab returns with its history after a restart. Rex's release notes say scrollback is not restored yet. Rex's docs say full history. Test it and word it to match.
5. **Considered and not recommended:** keeping FileVault on. macOS 26 can unlock the disk over SSH after a restart. But that needs Remote Login, which the guide turns off, and FileVault rules out automatic login, so Rex and Tailscale would still not start by themselves.

---

## 11. Decisions that are yours

| # | Question | Why it matters |
|---|---|---|
| 1 | How much memory does the Mac mini have, and what share may environments use? | It sets how many run at once. Half is the cautious default. |
| 2 | Where do your agent settings live: a private repository, or a folder you copy over? | A fresh Mac has none. The seed needs a source. |
| 3 | Claude Code inside environments: your subscription token, or an API key with a spending cap, if the gateway does not work? | A stolen subscription token costs your allowance until you revoke it. A capped key costs at most the cap, and you pay per use. |
| 4 | Create a GitHub App and install it on your repositories? | It is what lets any repository work with no per-repository setup. About five minutes, once. |
| 5 | Secrets in the Mac's keychain with 1Password as the record, or read from 1Password each time? | The first is simpler and works offline. The second can be cut off from anywhere. |
| 6 | iOS: one lab at a time? | The strict reading of Apple's licence: the clean image and one lab are the two copies. A looser reading would allow a second lab, for a second repository. How many slots a lab has is set by memory, not by the licence. |
| 7 | If Apple `container` fails phase 0: Lima (slower starts) or Docker Sandboxes (a Docker account, closed source)? | It is the fallback. |
| 8 | Should agents inside an environment run without permission prompts? | It is the main payoff of isolation. My advice: yes, once the network rule is proven and decision 3 is made, because what an environment holds is then small and known. |
| 9 | The names `grx` and `parley`. | Cheap to change now. |

---

## 12. Main risks

- **The network rule may not be enforceable with Apple's tool.** It is the first test and a stop condition.
- **Apple `container` is young for this job.** A release every two to four weeks, no automatic restart of containers, memory never returned, and an open macOS 27.0 bug that hangs it.
- **The custom parts are many:** a launcher, a messenger, a setup program, a VM recipe. Phase 0 exists so that none is written on a guess, and each later phase is useful without the next.
- **Several simulators in one VM is the least proven part.** Nobody I found has run Xcode 27 simulators with no window inside a VM, and the memory figures are other people's. Phase 0 E tests it before anything is built on it.
- **A token inside an environment can be stolen.** Kept small by scope and lifetime, and by the choice in decision 3.
- **Agents talking to agents cost tokens and can loop.** The limits in `parley` are not optional.
- **Rex moves fast**, with a server preview about every three days. The plan touches Rex in two small places.
- **macOS updates can reset privacy grants.** Run the audit after every update.

---

## 13. Review record

The first draft was reviewed on 2026-12-13 by GPT Astra 6.3 and Gemini 4 Neon, each run through omp, read-only, with the research notes and Rex's docs. Both said the draft was not ready to build from, and they agreed on why. I checked their claims against each tool's own docs before changing anything.

| What they found | What changed |
|---|---|
| Network isolation was left to the last step. Containers could reach each other, the Mac and the home network. | The network rule is now part of the design from the first phase, and a stop condition. |
| The credential design contradicted itself, and a token minted at start would expire after an hour. | One design: a GitHub App with renewal from the Mac. |
| The read-only disk plus an empty home volume had no working layout for mise and rustup, and Swift was missing. | The layout table in 4.1. |
| The setup order would fail on a fresh Mac, and services were installed before their programs existed. | New order in 4.9. `server.toml` stays the one source. |
| The Rex script added a tab to the current session and could act on the wrong Mac. | It creates a session on the named Mac. The Shortcut is the main route. The sketch was removed. |
| Waking an idle Claude Code agent would stop working after ten minutes. | Three documented ways, tested in order, and an honest fallback. |
| Two reused macOS VMs are not isolated between tasks, and a third stored image would break the two-copy limit. | One clean image and one working copy. |
| The budget left out the macOS VM, the image builder and stopped environments, and its example did not add up. | 4.4 and the example in section 5. |
| The build order tested things before they existed. | Phase 0 proves each thing by hand first. Setup comes last. |
| Several labels were stronger than the evidence, and three statements were wrong. | Fixed: where the timings were measured, what Rex restores, and how Claude Code's own messaging works. |

Where they disagreed, I chose: a GitHub App over hand-made tokens (Astra's view), the Python setup over mise's host settings (Neon's view), and keeping iOS in this plan as a late phase where Neon would move it to a second document.

**Changed after that review.** On 2026-12-14 section 4.8 was rewritten around one lab with several simulators, with the rows that belong to it in sections 2 to 9, 11 and 12. It follows research into Cua and into testing several features of one app at once: five topics, each fact-checked against the tools' own repositories. Of 86 claims, 61 were confirmed, 25 were corrected in part and none was refuted. Astra and Neon have not seen this change. One fresh reviewer read it before it was committed and found no blockers. Its findings on this change are applied.
