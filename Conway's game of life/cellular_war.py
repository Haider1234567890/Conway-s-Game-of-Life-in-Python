import pygame
import random
from collections import Counter

pygame.init()

Black = (0, 0, 0)
GREY = (128, 128, 128)
GREEN = (0, 255, 0)

TEAM_COLORS = [
    (0, 220, 0),     # civilisation 1: green
    (220, 40, 40),   # civilisation 2: red
    (60, 140, 255),  # civilisation 3: blue
]

WIDTH, HEIGHT = 800, 800
TILE_SIZE = 10
GRID_WIDTH = WIDTH // TILE_SIZE
GRID_HEIGHT = HEIGHT // TILE_SIZE
FPS = 60

# --- tuning ---
CONVERSION_ENABLED = True
CONVERSION_RIVAL_MIN = 4      # rival needs >=4 neighbors to flip a cell
CONVERSION_OWN_MAX = 1        # and the cell has <=1 of its own
SPAWN_BLOB_SIZE = 500         # cells per team when pressing 1/2/3
SPAWN_BLOB_RADIUS = 12        # tiles around a random seed point

screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()


def draw_grid(positions):
    for (col, row), team in positions.items():
        top_left = (col * TILE_SIZE, row * TILE_SIZE)
        pygame.draw.rect(screen, TEAM_COLORS[team], (*top_left, TILE_SIZE, TILE_SIZE))

    for row in range(GRID_HEIGHT):
        pygame.draw.line(screen, Black, (0, row * TILE_SIZE), (WIDTH, row * TILE_SIZE))
    for col in range(GRID_WIDTH):
        pygame.draw.line(screen, Black, (col * TILE_SIZE, 0), (col * TILE_SIZE, HEIGHT))


def get_neighbours(pos):
    x, y = pos
    out = []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            out.append(((x + dx) % GRID_WIDTH, (y + dy) % GRID_HEIGHT))
    return out


def adjust_grid(positions):
    """
    War rules:
      Survival: total live neighbors in (2,3) AND at least 1 same-team neighbor.
                (A cell with 2-3 neighbors but none of its own team dies — it's isolated.)
      Birth:    empty cell with exactly 3 live neighbors is born into the MAJORITY team
                of those 3 parents (ties broken randomly).
      Conversion: a surviving cell with >=4 rivals and <=1 ally flips to the strongest rival.
    """
    all_neighbours = set()
    for pos in positions:
        all_neighbours.update(get_neighbours(pos))

    new_positions = {}

    for pos, team in positions.items():
        team_counts = Counter()
        for n in get_neighbours(pos):
            if n in positions:
                team_counts[positions[n]] += 1

        total = sum(team_counts.values())
        own = team_counts.get(team, 0)

        # survive only if enough total neighbors AND at least one ally
        if total in (2, 3) and own >= 1:
            new_team = team
            if CONVERSION_ENABLED:
                rivals = [(t, c) for t, c in team_counts.items() if t != team]
                if rivals:
                    rival_team, rival_count = max(rivals, key=lambda x: x[1])
                    if rival_count >= CONVERSION_RIVAL_MIN and own <= CONVERSION_OWN_MAX:
                        new_team = rival_team
            new_positions[pos] = new_team

    # ---- Births ----
    for pos in all_neighbours:
        if pos in positions:
            continue

        team_counts = Counter()
        for n in get_neighbours(pos):
            if n in positions:
                team_counts[positions[n]] += 1

        total = sum(team_counts.values())
        if total != 3:
            continue

        # majority team of the 3 parents wins
        best_count = max(team_counts.values())
        winners = [t for t, c in team_counts.items() if c == best_count]
        new_positions[pos] = random.choice(winners)

    return new_positions


def gen(num):
    """Random multi-team soup."""
    out = {}
    for _ in range(num):
        pos = (random.randrange(0, GRID_HEIGHT), random.randrange(0, GRID_WIDTH))
        out[pos] = random.randrange(len(TEAM_COLORS))
    return out


def spawn_blob(positions, team, size, radius):
    """Spawn a clustered blob of one team at a random empty-ish location."""
    # pick a seed near the center-ish to avoid edges
    cx = random.randrange(radius, GRID_WIDTH - radius)
    cy = random.randrange(radius, GRID_HEIGHT - radius)

    placed = 0
    attempts = 0
    while placed < size and attempts < size * 30:
        attempts += 1
        dx = random.randint(-radius, radius)
        dy = random.randint(-radius, radius)
        # gaussian-ish falloff: reject cells far from center
        if dx * dx + dy * dy > radius * radius:
            continue
        pos = ((cx + dx) % GRID_WIDTH, (cy + dy) % GRID_HEIGHT)
        if pos not in positions:
            positions[pos] = team
            placed += 1


def main():
    running = True
    playing = False
    count = 0
    update_freq = 5

    positions = {}

    # start with a big soup so it's not empty
    positions = gen(GRID_WIDTH * GRID_HEIGHT // 4)

    while running:
        clock.tick(FPS)

        if playing:
            count += 1

        if count >= update_freq:
            count = 0
            positions = adjust_grid(positions)

        # mutation: small chance to inject a random cell with a random team
        if playing and random.random() < 0.005:
            pos = (random.randrange(GRID_WIDTH), random.randrange(GRID_HEIGHT))
            positions[pos] = random.randrange(len(TEAM_COLORS))

        # caption with live team stats
        caption = "Playing" if playing else "Paused"
        team_counts = Counter(positions.values())
        stats = "  |  ".join(
            f"T{t}:{team_counts.get(t, 0)}" for t in range(len(TEAM_COLORS))
        )
        pygame.display.set_caption(f"{caption}  —  {stats}  (total {len(positions)})")

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.MOUSEBUTTONDOWN:
                x, y = pygame.mouse.get_pos()
                col = x // TILE_SIZE
                row = y // TILE_SIZE
                pos = (col, row)

                if event.button == 1:      # left click: paint / cycle team
                    if pos in positions:
                        positions[pos] = (positions[pos] + 1) % len(TEAM_COLORS)
                    else:
                        positions[pos] = 0
                elif event.button == 3:    # right click: erase
                    positions.pop(pos, None)

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    playing = not playing
                if event.key == pygame.K_c:
                    positions = {}
                    playing = False
                    count = 0
                if event.key == pygame.K_g:
                    positions = gen(GRID_WIDTH * GRID_HEIGHT // 4)
                if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    team = event.key - pygame.K_1
                    spawn_blob(positions, team, SPAWN_BLOB_SIZE, SPAWN_BLOB_RADIUS)
                if event.key == pygame.K_r:
                    for p in positions:
                        positions[p] = random.randrange(len(TEAM_COLORS))
                if event.key in (pygame.K_PLUS, pygame.K_EQUALS):
                    update_freq = max(1, update_freq - 1)
                if event.key == pygame.K_MINUS:
                    update_freq = min(60, update_freq + 1)

        # trail overlay
        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.set_alpha(30)
        overlay.fill((0, 0, 0))
        screen.blit(overlay, (0, 0))
        draw_grid(positions)
        pygame.display.update()

    pygame.quit()


if __name__ == "__main__":
    main()