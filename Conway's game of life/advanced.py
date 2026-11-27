import pygame
import random
import math
from collections import defaultdict

pygame.init()

Black = (0, 0, 0)
GREY = (30, 30, 35)

TEAM_COLORS = [
    (0, 220, 0),
    (220, 40, 40),
    (60, 140, 255),
]

WIDTH, HEIGHT = 900, 900
FPS = 60

CELL_RADIUS   = 4.0
INFLUENCE_R   = 14.0
SURVIVE_MIN, SURVIVE_MAX = 2, 5
BIRTH_MIN, BIRTH_MAX     = 3, 4   
MAX_CELLS     = 4000       

REPULSION_STRENGTH = 18.0
FRICTION           = 0.90
MAX_SPEED          = 4.0

GRAVITY            = 0.35
BOUNCE             = 0.25
FLOOR_Y            = HEIGHT - 6

LIFE_EVERY_N_FRAMES = 4

screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()

class Cell:
    __slots__ = ("x", "y", "vx", "vy", "team", "age")
    def __init__(self, x, y, team, vx=0.0, vy=0.0):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.team = team
        self.age = 0

def build_spatial_hash(cells, cell_size):
    """Bucket cells into a grid for O(1)-ish neighbor queries."""
    grid = defaultdict(list)
    for i, c in enumerate(cells):
        grid[(int(c.x // cell_size), int(c.y // cell_size))].append(i)
    return grid

def neighbors_of(cell, cells, grid, cell_size, radius):
    """Yield indices of cells within `radius` (excluding self)."""
    cx = int(cell.x // cell_size)
    cy = int(cell.y // cell_size)
    r = radius
    r2 = r * r
    for gx in range(cx - 1, cx + 2):
        for gy in range(cy - 1, cy + 2):
            for idx in grid.get((gx, gy), ()):
                other = cells[idx]
                if other is cell:
                    continue
                dx = other.x - cell.x
                dy = other.y - cell.y
                if dx * dx + dy * dy <= r2:
                    yield idx, other

def physics_step(cells):
    """Cross-team repulsion + friction + gravity. Mutates cells in place."""
    # Use spatial hash for repulsion too
    hash_size = int(INFLUENCE_R)
    grid = build_spatial_hash(cells, hash_size)

    for cell in cells:
        ax = ay = 0.0
        for _, other in neighbors_of(cell, cells, grid, hash_size, INFLUENCE_R):
            if other.team == cell.team:
                continue
            dx = cell.x - other.x
            dy = cell.y - other.y
            d2 = dx * dx + dy * dy
            if d2 < 1e-6:
                ang = random.random() * math.tau
                ax += math.cos(ang) * REPULSION_STRENGTH
                ay += math.sin(ang) * REPULSION_STRENGTH
                continue
            d = math.sqrt(d2)
            f = REPULSION_STRENGTH * (1.0 - d / INFLUENCE_R) / d
            ax += dx * f
            ay += dy * f

        cell.vx += ax
        cell.vy += ay

    for cell in cells:
        cell.vy += GRAVITY

        cell.vx *= FRICTION
        cell.vy *= FRICTION

        sp2 = cell.vx * cell.vx + cell.vy * cell.vy
        if sp2 > MAX_SPEED * MAX_SPEED:
            sp = math.sqrt(sp2)
            cell.vx = cell.vx / sp * MAX_SPEED
            cell.vy = cell.vy / sp * MAX_SPEED

        cell.x += cell.vx
        cell.y += cell.vy

        if cell.x < CELL_RADIUS:
            cell.x = CELL_RADIUS
            cell.vx = abs(cell.vx) * BOUNCE
        elif cell.x > WIDTH - CELL_RADIUS:
            cell.x = WIDTH - CELL_RADIUS
            cell.vx = -abs(cell.vx) * BOUNCE

        if cell.y > FLOOR_Y:
            cell.y = FLOOR_Y
            cell.vy = -abs(cell.vy) * BOUNCE
            cell.vx *= 0.7

        if cell.y < CELL_RADIUS:
            cell.y = CELL_RADIUS
            cell.vy = abs(cell.vy) * BOUNCE


def life_step(cells):
    """Continuous Life with team rules; returns new list of cells."""
    hash_size = int(INFLUENCE_R)
    grid = build_spatial_hash(cells, hash_size)
    new_cells = []
    new_cells_append = new_cells.append

    for cell in cells:
        own = 0
        total = 0
        rival_by_team = defaultdict(int)
        for _, other in neighbors_of(cell, cells, grid, hash_size, INFLUENCE_R):
            total += 1
            if other.team == cell.team:
                own += 1
            else:
                rival_by_team[other.team] += 1

        if not (SURVIVE_MIN <= total <= SURVIVE_MAX):
            continue
        if own < 1:
            continue
        if rival_by_team:
            strongest_team, strongest_count = max(
                rival_by_team.items(), key=lambda kv: kv[1]
            )
            if strongest_count >= 5 and own <= 1:
                cell.team = strongest_team

        cell.age += 1
        new_cells_append(cell)

    born = 0
    for cell in cells:
        if len(new_cells) >= MAX_CELLS:
            break
      
        for _ in range(3):
            ang = random.random() * math.tau
            dist = INFLUENCE_R * (0.6 + 0.4 * random.random())
            nx = cell.x + math.cos(ang) * dist
            ny = cell.y + math.sin(ang) * dist
            if not (CELL_RADIUS < nx < WIDTH - CELL_RADIUS):
                continue
            if not (CELL_RADIUS < ny < FLOOR_Y - CELL_RADIUS):
                continue

            team_counts = defaultdict(int)
            total = 0
            probe = Cell(nx, ny, -1)
            for _, other in neighbors_of(probe, cells, grid, hash_size, INFLUENCE_R):
                total += 1
                team_counts[other.team] += 1

            if BIRTH_MIN <= total <= BIRTH_MAX:
                best_count = max(team_counts.values())
                winners = [t for t, c in team_counts.items() if c == best_count]
                new_team = random.choice(winners)
                new_cells_append(Cell(nx, ny, new_team))
                born += 1
                if len(new_cells) >= MAX_CELLS:
                    break

    return new_cells

def draw(cells, trail_overlay):
 
    screen.blit(trail_overlay, (0, 0))
    trail_overlay.fill((0, 0, 0))

    for c in cells:
        color = TEAM_COLORS[c.team % len(TEAM_COLORS)]
        pygame.draw.circle(
            screen, color, (int(c.x), int(c.y)), int(CELL_RADIUS)
        )

    pygame.draw.line(screen, (80, 80, 80), (0, FLOOR_Y), (WIDTH, FLOOR_Y))

def gen(num):
    out = []
    for _ in range(num):
        x = random.uniform(CELL_RADIUS, WIDTH - CELL_RADIUS)
        y = random.uniform(CELL_RADIUS, FLOOR_Y - CELL_RADIUS)
        out.append(Cell(x, y, random.randrange(len(TEAM_COLORS))))
    return out

def spawn_blob(cells, team, size, radius):
    if not cells:
        cx, cy = WIDTH / 2, HEIGHT / 3
    else:
        seed = random.choice(cells)
        cx, cy = seed.x, seed.y

    for _ in range(size):
        ang = random.random() * math.tau
        r = radius * math.sqrt(random.random())
        x = cx + math.cos(ang) * r
        y = cy + math.sin(ang) * r
        x = max(CELL_RADIUS, min(WIDTH - CELL_RADIUS, x))
        y = max(CELL_RADIUS, min(FLOOR_Y - CELL_RADIUS, y))
        if len(cells) < MAX_CELLS:
            cells.append(Cell(x, y, team))

def main():
    running = True
    playing = False
    frame = 0
    update_freq = LIFE_EVERY_N_FRAMES

    cells = gen(1200)

    trail_overlay = pygame.Surface((WIDTH, HEIGHT))
    trail_overlay.set_alpha(25)
    trail_overlay.fill((0, 0, 0))

    while running:
        clock.tick(FPS)
        frame += 1

        physics_step(cells)

        if playing and frame % update_freq == 0:
            cells = life_step(cells)

        if playing and random.random() < 0.004 and len(cells) < MAX_CELLS:
            x = random.uniform(CELL_RADIUS, WIDTH - CELL_RADIUS)
            y = random.uniform(CELL_RADIUS, FLOOR_Y - CELL_RADIUS)
            cells.append(Cell(x, y, random.randrange(len(TEAM_COLORS))))

        counts = [0] * len(TEAM_COLORS)
        for c in cells:
            counts[c.team] += 1
        stats = "  |  ".join(f"T{t}:{counts[t]}" for t in range(len(TEAM_COLORS)))
        pygame.display.set_caption(
            f"{'Playing' if playing else 'Paused'}  —  {stats}  (n={len(cells)})"
        )

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                if event.button == 1:
                    for _ in range(20):
                        ang = random.random() * math.tau
                        r = random.random() * 18
                        x = mx + math.cos(ang) * r
                        y = my + math.sin(ang) * r
                        if len(cells) < MAX_CELLS:
                            cells.append(Cell(x, y, 0))
                elif event.button == 3:
                    to_remove = []
                    for c in cells:
                        if (c.x - mx) ** 2 + (c.y - my) ** 2 < 20 ** 2:
                            to_remove.append(c)
                    for c in to_remove:
                        cells.remove(c)

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    playing = not playing
                elif event.key == pygame.K_c:
                    cells = []
                    playing = False
                elif event.key == pygame.K_g:
                    cells = gen(1200)
                elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    team = event.key - pygame.K_1
                    spawn_blob(cells, team, 400, 60)
                elif event.key in (pygame.K_PLUS, pygame.K_EQUALS):
                    update_freq = max(1, update_freq - 1)
                elif event.key == pygame.K_MINUS:
                    update_freq = min(20, update_freq + 1)
                elif event.key == pygame.K_r:
                    for c in cells:
                        c.team = random.randrange(len(TEAM_COLORS))

        screen.fill(GREY)
        draw(cells, trail_overlay)
        pygame.display.update()

    pygame.quit()


if __name__ == "__main__":
    main()