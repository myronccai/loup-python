"""
    Random number generation, compatible with CPython 3.12's random module.

    The generator core (MT19937) lives in the native _random module; the
    algorithms here follow CPython's random.py so that a seeded generator
    produces the same sequences as CPython for int and float seeds.
"""

import _random
import math

__all__ = ["Random", "SystemRandom", "seed", "random", "uniform", "triangular",
           "randint", "choice", "randrange", "sample", "shuffle", "choices",
           "normalvariate", "lognormvariate", "expovariate", "vonmisesvariate",
           "gammavariate", "gauss", "betavariate", "paretovariate",
           "weibullvariate", "getstate", "setstate", "getrandbits",
           "binomialvariate"]

NV_MAGICCONST = 4 * math.exp(-0.5) / math.sqrt(2.0)
TWOPI = 2.0 * math.pi
LOG4 = math.log(4.0)
SG_MAGICCONST = 1.0 + math.log(4.5)
BPF = 53
RECIP_BPF = 2 ** -BPF
VERSION = 3


def _index(value: object) -> int:
    """
        Converts a value to an int the way operator.index() does.

        :param value: The value to convert.

        :returns: The integer value.
        :raises: TypeError
    """
    if isinstance(value, bool) or not isinstance(value, int):
        if isinstance(value, int):
            result = int(value)
            return result
        err_msg = f"'{type(value).__name__}' object cannot be interpreted as an integer"
        raise TypeError(err_msg)
    result = value
    return result


def _bisect_right(seq: list, x: float, lo: int, hi: int) -> int:
    """
        Returns the insertion point for x in the sorted slice seq[lo:hi].

        :param seq: A sorted list.
        :param x: The value to locate.
        :param lo: First index of the slice.
        :param hi: End index of the slice.

        :returns: The index after any entries equal to x.
    """
    while lo < hi:
        mid = (lo + hi) // 2
        if x < seq[mid]:
            hi = mid
        else:
            lo = mid + 1
    return lo


class Random:
    """
        A Mersenne Twister generator with its own state.
    """

    def __init__(self, x: object = None):
        """
            Creates a generator seeded from x (or from the clock when None).

            :param x: The seed.
        """
        self._handle = _random.new()
        self.gauss_next = None
        self.seed(a=x)

    def seed(self, a: object = None, version: int = 2) -> None:
        """
            Initializes the generator state.

            :param a: None, an int, a float, a str, bytes or a bytearray.
                str and bytes seeds give sequences that differ from
                CPython's.
            :param version: Accepted for compatibility.

            :raises: TypeError
        """
        if isinstance(a, (bytes, bytearray)):
            a = a.decode("latin-1")
        if a is not None and not isinstance(a, (int, float, str)):
            err_msg = ("The only supported seed types are:\n"
                       "None, int, float, str, bytes, and bytearray.")
            raise TypeError(err_msg)
        if isinstance(a, float):
            a = hash(a)
        _random.seed(self._handle, a)
        self.gauss_next = None
        return

    def random(self) -> float:
        """
            Returns the next random float in [0.0, 1.0).

            :returns: The float.
        """
        result = _random.random(self._handle)
        return result

    def getrandbits(self, k: int) -> int:
        """
            Returns a non-negative int with k random bits.

            :param k: Number of bits.

            :returns: The random int.
        """
        result = _random.getrandbits(self._handle, k)
        return result

    def getstate(self) -> tuple:
        """
            Returns an object capturing the generator state.

            :returns: A tuple usable with setstate().
        """
        internal = _random.getstate(self._handle)
        result = (VERSION, internal, self.gauss_next)
        return result

    def setstate(self, state: tuple) -> None:
        """
            Restores the state captured by getstate().

            :param state: The tuple returned by getstate().

            :raises: ValueError
        """
        version, internal, gauss_next = state
        if version != VERSION:
            err_msg = f"state with version {version} passed to Random.setstate() of version {VERSION}"
            raise ValueError(err_msg)
        _random.setstate(self._handle, internal)
        self.gauss_next = gauss_next
        return

    def _randbelow(self, n: int) -> int:
        """
            Returns a random int in [0, n) for n > 0.

            :param n: The exclusive upper bound.

            :returns: The random int.
        """
        k = n.bit_length()
        r = self.getrandbits(k)
        while r >= n:
            r = self.getrandbits(k)
        return r

    def randrange(self, start: int, stop: object = None, step: int = 1) -> int:
        """
            Returns a random item from range(start, stop, step).

            :param start: The start, or the stop when stop is omitted.
            :param stop: The exclusive end.
            :param step: The step.

            :returns: The chosen int.
            :raises: ValueError, TypeError
        """
        istart = _index(value=start)
        if stop is None:
            if step != 1:
                raise TypeError("Missing a non-None stop argument")
            if istart > 0:
                result = self._randbelow(n=istart)
                return result
            raise ValueError("empty range for randrange()")
        istop = _index(value=stop)
        width = istop - istart
        istep = _index(value=step)
        if istep == 1:
            if width > 0:
                result = istart + self._randbelow(n=width)
                return result
            err_msg = f"empty range in randrange({start}, {stop})"
            raise ValueError(err_msg)
        if istep > 0:
            n = (width + istep - 1) // istep
        elif istep < 0:
            n = (width + istep + 1) // istep
        else:
            raise ValueError("zero step for randrange()")
        if n <= 0:
            err_msg = f"empty range in randrange({start}, {stop}, {step})"
            raise ValueError(err_msg)
        result = istart + istep * self._randbelow(n=n)
        return result

    def randint(self, a: int, b: int) -> int:
        """
            Returns a random int N with a <= N <= b.

            :param a: The lower bound.
            :param b: The upper bound (inclusive).

            :returns: The random int.
        """
        result = self.randrange(start=a, stop=b + 1)
        return result

    def choice(self, seq: object) -> object:
        """
            Returns a random element of a non-empty sequence.

            :param seq: The sequence.

            :returns: The element.
            :raises: IndexError
        """
        if len(seq) == 0:
            raise IndexError("Cannot choose from an empty sequence")
        index = self._randbelow(n=len(seq))
        result = seq[index]
        return result

    def shuffle(self, x: list) -> None:
        """
            Shuffles a list in place.

            :param x: The list.
        """
        for i in reversed(range(1, len(x))):
            j = self._randbelow(n=i + 1)
            x[i], x[j] = x[j], x[i]
        return

    def sample(self, population: object, k: int, *, counts: object = None) -> list:
        """
            Returns k unique elements chosen from the population.

            :param population: A sequence (sets are not accepted).
            :param k: Number of elements.
            :param counts: Optional repeat counts for each element.

            :returns: The list of chosen elements.
            :raises: TypeError, ValueError
        """
        if isinstance(population, (set, frozenset, dict)):
            raise TypeError("Population must be a sequence.  For dicts or sets, use sorted(d).")
        n = len(population)
        if counts is not None:
            cum_counts = []
            total = 0
            for c in counts:
                total += c
                cum_counts.append(total)
            if len(cum_counts) != n:
                raise ValueError("The number of counts does not match the population")
            if not isinstance(total, int):
                raise TypeError("Counts must be integers")
            if total <= 0:
                raise ValueError("Total of counts must be greater than zero")
            selections = self.sample(population=range(total), k=k)
            result = [population[_bisect_right(seq=cum_counts, x=s, lo=0, hi=n)] for s in selections]
            return result
        if k < 0 or k > n:
            raise ValueError("Sample larger than population or is negative")
        result = [None] * k
        setsize = 21
        if k > 5:
            setsize += 4 ** math.ceil(math.log(k * 3, 4))
        if n <= setsize:
            pool = list(population)
            for i in range(k):
                j = self._randbelow(n=n - i)
                result[i] = pool[j]
                pool[j] = pool[n - i - 1]
        else:
            selected = set()
            for i in range(k):
                j = self._randbelow(n=n)
                while j in selected:
                    j = self._randbelow(n=n)
                selected.add(j)
                result[i] = population[j]
        return result

    def choices(self, population: object, weights: object = None, *, cum_weights: object = None, k: int = 1) -> list:
        """
            Returns k elements chosen with replacement.

            :param population: The sequence to choose from.
            :param weights: Optional relative weights.
            :param cum_weights: Optional cumulative weights.
            :param k: Number of elements.

            :returns: The list of chosen elements.
            :raises: TypeError, ValueError
        """
        n = len(population)
        if cum_weights is None:
            if weights is None:
                nf = n + 0.0
                result = [population[math.floor(self.random() * nf)] for _ in range(k)]
                return result
            cum_weights = []
            acc = 0
            for w in weights:
                acc = acc + w
                cum_weights.append(acc)
        elif weights is not None:
            raise TypeError("Cannot specify both weights and cumulative weights")
        if len(cum_weights) != n:
            raise ValueError("The number of weights does not match the population")
        total = cum_weights[-1] + 0.0
        if total <= 0.0:
            raise ValueError("Total of weights must be greater than zero")
        if not math.isfinite(total):
            raise ValueError("Total of weights must be finite")
        hi = n - 1
        result = [population[_bisect_right(seq=cum_weights, x=self.random() * total, lo=0, hi=hi)] for _ in range(k)]
        return result

    def uniform(self, a: float, b: float) -> float:
        """
            Returns a random float N with a <= N <= b.

            :param a: One end of the range.
            :param b: The other end.

            :returns: The float.
        """
        result = a + (b - a) * self.random()
        return result

    def triangular(self, low: float = 0.0, high: float = 1.0, mode: object = None) -> float:
        """
            Triangular distribution.

            :param low: Lower limit.
            :param high: Upper limit.
            :param mode: Peak (default: midpoint).

            :returns: The float.
        """
        u = self.random()
        if mode is None:
            c = 0.5
        elif high == low:
            return low
        else:
            c = (mode - low) / (high - low)
        if u > c:
            u = 1.0 - u
            c = 1.0 - c
            low, high = high, low
        result = low + (high - low) * math.sqrt(u * c)
        return result

    def normalvariate(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        """
            Normal distribution (Kinderman and Monahan method).

            :param mu: Mean.
            :param sigma: Standard deviation.

            :returns: The float.
        """
        while True:
            u1 = self.random()
            u2 = 1.0 - self.random()
            z = NV_MAGICCONST * (u1 - 0.5) / u2
            zz = z * z / 4.0
            if zz <= -math.log(u2):
                break
        result = mu + z * sigma
        return result

    def gauss(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        """
            Gaussian distribution (faster than normalvariate, not thread safe).

            :param mu: Mean.
            :param sigma: Standard deviation.

            :returns: The float.
        """
        z = self.gauss_next
        self.gauss_next = None
        if z is None:
            x2pi = self.random() * TWOPI
            g2rad = math.sqrt(-2.0 * math.log(1.0 - self.random()))
            z = math.cos(x2pi) * g2rad
            self.gauss_next = math.sin(x2pi) * g2rad
        result = mu + z * sigma
        return result

    def lognormvariate(self, mu: float, sigma: float) -> float:
        """
            Log normal distribution.

            :param mu: Mean of the underlying normal distribution.
            :param sigma: Its standard deviation.

            :returns: The float.
        """
        result = math.exp(self.normalvariate(mu=mu, sigma=sigma))
        return result

    def expovariate(self, lambd: float = 1.0) -> float:
        """
            Exponential distribution.

            :param lambd: 1.0 divided by the desired mean.

            :returns: The float.
        """
        result = -math.log(1.0 - self.random()) / lambd
        return result

    def vonmisesvariate(self, mu: float, kappa: float) -> float:
        """
            Circular data distribution.

            :param mu: Mean angle in radians.
            :param kappa: Concentration parameter.

            :returns: The float.
        """
        if kappa <= 1e-6:
            result = TWOPI * self.random()
            return result
        s = 0.5 / kappa
        r = s + math.sqrt(1.0 + s * s)
        while True:
            u1 = self.random()
            z = math.cos(math.pi * u1)
            d = z / (r + z)
            u2 = self.random()
            if u2 < 1.0 - d * d or u2 <= (1.0 - d) * math.exp(d):
                break
        q = 1.0 / r
        f = (q + z) / (1.0 + q * z)
        u3 = self.random()
        if u3 > 0.5:
            theta = (mu + math.acos(f)) % TWOPI
        else:
            theta = (mu - math.acos(f)) % TWOPI
        return theta

    def gammavariate(self, alpha: float, beta: float) -> float:
        """
            Gamma distribution.

            :param alpha: Shape (> 0).
            :param beta: Scale (> 0).

            :returns: The float.
            :raises: ValueError
        """
        if alpha <= 0.0 or beta <= 0.0:
            raise ValueError("gammavariate: alpha and beta must be > 0.0")
        if alpha > 1.0:
            ainv = math.sqrt(2.0 * alpha - 1.0)
            bbb = alpha - LOG4
            ccc = alpha + ainv
            while True:
                u1 = self.random()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - self.random()
                v = math.log(u1 / (1.0 - u1)) / ainv
                x = alpha * math.exp(v)
                z = u1 * u1 * u2
                r = bbb + ccc * v - x
                if r + SG_MAGICCONST - 4.5 * z >= 0.0 or r >= math.log(z):
                    result = x * beta
                    return result
        if alpha == 1.0:
            result = -math.log(1.0 - self.random()) * beta
            return result
        while True:
            u = self.random()
            b = (math.e + alpha) / math.e
            p = b * u
            if p <= 1.0:
                x = p ** (1.0 / alpha)
            else:
                x = -math.log((b - p) / alpha)
            u1 = self.random()
            if p > 1.0:
                if u1 <= x ** (alpha - 1.0):
                    break
            elif u1 <= math.exp(-x):
                break
        result = x * beta
        return result

    def betavariate(self, alpha: float, beta: float) -> float:
        """
            Beta distribution.

            :param alpha: First shape parameter (> 0).
            :param beta: Second shape parameter (> 0).

            :returns: A float between 0 and 1.
        """
        y = self.gammavariate(alpha=alpha, beta=1.0)
        if y != 0:
            result = y / (y + self.gammavariate(alpha=beta, beta=1.0))
            return result
        return 0.0

    def paretovariate(self, alpha: float) -> float:
        """
            Pareto distribution.

            :param alpha: Shape parameter.

            :returns: The float.
        """
        u = 1.0 - self.random()
        result = u ** (-1.0 / alpha)
        return result

    def weibullvariate(self, alpha: float, beta: float) -> float:
        """
            Weibull distribution.

            :param alpha: Scale parameter.
            :param beta: Shape parameter.

            :returns: The float.
        """
        u = 1.0 - self.random()
        result = alpha * (-math.log(u)) ** (1.0 / beta)
        return result

    def binomialvariate(self, n: int = 1, p: float = 0.5) -> int:
        """
            Binomial distribution (number of successes in n trials). Uses
            simple trials, so results differ from CPython for n * p >= 10.

            :param n: Number of trials.
            :param p: Probability of success.

            :returns: The count of successes.
            :raises: ValueError
        """
        if n < 0:
            raise ValueError("n must be non-negative")
        if p <= 0.0 or p >= 1.0:
            if p == 0.0:
                return 0
            if p == 1.0:
                return n
            raise ValueError("p must be in the range 0.0 <= p <= 1.0")
        count = 0
        for _ in range(n):
            if self.random() < p:
                count += 1
        return count


class SystemRandom(Random):
    """
        Alias of Random seeded from the clock (no OS entropy source).
    """


_inst = Random()
seed = _inst.seed
random = _inst.random
uniform = _inst.uniform
triangular = _inst.triangular
randint = _inst.randint
choice = _inst.choice
randrange = _inst.randrange
sample = _inst.sample
shuffle = _inst.shuffle
choices = _inst.choices
normalvariate = _inst.normalvariate
lognormvariate = _inst.lognormvariate
expovariate = _inst.expovariate
vonmisesvariate = _inst.vonmisesvariate
gammavariate = _inst.gammavariate
gauss = _inst.gauss
betavariate = _inst.betavariate
paretovariate = _inst.paretovariate
weibullvariate = _inst.weibullvariate
binomialvariate = _inst.binomialvariate
getstate = _inst.getstate
setstate = _inst.setstate
getrandbits = _inst.getrandbits
