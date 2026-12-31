# Day 5 · RSA and Diffie–Hellman

## 1. Modular arithmetic

For integers `a`, `n`, and remainder `r`,

```text
a mod n = r
```

means that `a = qn + r`, where `0 ≤ r < n`.

**Example**

```text
343 = 6 × 55 + 13

343 mod 55 = 13
```

Two numbers are congruent modulo `n` when they have the same remainder:

```text
a ≡ b (mod n)  means  n divides (a - b)
```

Calculations can be reduced at every step:

```text
(ab) mod n = ((a mod n)(b mod n)) mod n
```

## 2. RSA

RSA uses one exponent for encryption and another for decryption.

| Quantity | Definition | Role |
| --- | --- | --- |
| `p`, `q` | Secret primes | Used to build the modulus and private exponent |
| `n` | `p × q` | Public modulus |
| `φ(n)` | `(p − 1)(q − 1)` | Euler's totient for RSA's toy setup |
| `e` | Public exponent | Must satisfy `gcd(e, φ(n)) = 1` |
| `d` | Private exponent | Multiplicative inverse of `e` modulo `φ(n)` |
| `m` | Message number | Plaintext |
| `c` | Ciphertext number | `m^e mod n` |

### Key relationships

```text
Public key:  (n, e)
Private key: (n, d)

Encryption:  c ≡ m^e mod n
Decryption:  m ≡ c^d mod n

e × d ≡ 1 mod φ(n)
```

The last congruence means:

```text
ed = kφ(n) + 1
```

for some integer `k`.

### Why decryption works

For a message `m` coprime to `n`, Euler's theorem gives:

```text
m^φ(n) ≡ 1 mod n
```

Therefore:

```text
c^d
≡ (m^e)^d
≡ m^(ed)
≡ m^(kφ(n) + 1)
≡ (m^φ(n))^k × m
≡ 1^k × m
≡ m mod n
```

## 3. Sample request flow

Bob owns the private key. Only his public key is shared with Alice.

```mermaid
sequenceDiagram
    participant B as Bob
    participant A as Alice

    Note over B: Generate private and public keys
    B->>A: Share public key (n = 55, e = 3)
    Note over A: Treat 7 as m
    Note over A: Encrypt c = 7^3 mod 55 = 13
    A->>B: Send ciphertext c = 13
    Note over B: Decrypt m = 13^27 mod 55 = 7
    B-->>A: Original message received: 7
```

The network can see the public key and ciphertext, but it cannot use only the public key to decrypt the ciphertext.

![Alice sends ciphertext 13 to Bob. An observer sees the ciphertext in transit.](assets/ciphertext.jpg)

### Man-in-the-middle attack

RSA encryption protects the confidentiality of a message. It does not prove that the public key belongs to Bob unless Alice verifies it through a certificate or another trusted channel.

```mermaid
sequenceDiagram
    participant B as Bob
    participant M as Mallory (MITM)
    participant A as Alice

    B->>M: Bob's real public key
    M->>A: Mallory substitutes her public key
    Note over A: Encrypt 7 with Mallory's public key
    A->>M: Ciphertext encrypted for Mallory
    M->>M: Decrypt 7
    M->>B: Re-encrypt 7 with Bob's public key
    B-->>M: Bob decrypts a message that appears to come from Alice
```

If Mallory replaces Bob's public key, Alice unknowingly encrypts to Mallory. Mallory can then decrypt Alice's message and forward it to Bob after re-encrypting it.

Alice can reduce this risk by verifying the public key with a trusted certificate authority, a signature, a certificate chain, or a secure out-of-band check.

## 4. Worked RSA example

### Step 1: Choose primes

```text
p = 5
q = 11
n = p × q = 55
φ(n) = (p − 1)(q − 1) = 4 × 10 = 40
```

The public modulus is `55`, and the two secret primes are `5` and `11`.

### Step 2: Choose the public exponent

Choose `e = 3` because:

```text
gcd(3, 40) = 1
```

This means `3` has a modular inverse modulo `40`.

### Step 3: Find the private exponent

Find `d` such that:

```text
3d ≡ 1 mod 40
```

Test multiples of `40` until adding `1` is divisible by `3`:

```text
40 × 1 + 1 = 41  (not divisible by 3)
40 × 2 + 1 = 81  (divisible by 3)

d = 81 ÷ 3 = 27
```

Thus:

```text
Public key:  (55, 3)
Private key: (55, 27)
ed = 3 × 27 = 81 = 2 × 40 + 1
```

### Step 4: Encrypt

Encrypt message `m = 7`:

```text
c ≡ 7^3 mod 55
  ≡ 343 mod 55
  ≡ 13
```

The ciphertext is `13`.

### Step 5: Decrypt

Decrypt `c = 13`:

```text
m ≡ 13^27 mod 55
  ≡ 7 mod 55
```

The round trip is:

```text
7 --encrypt--> 13 --decrypt--> 7
```

For this message:

```text
7^40 ≡ 1 mod 55

7^81
≡ (7^40)^2 × 7
≡ 1^2 × 7
≡ 7 mod 55
```

### RSA security boundary

Factoring a real modulus would reveal `p` and `q`, allowing an attacker to calculate the private exponent. Real RSA therefore uses much larger primes.

Production RSA also uses padding schemes and standard formats:

- RSA-OAEP for encryption
- RSA-PSS for signatures
- `λ(n) = lcm(p − 1, q − 1)` in standards that use the least common multiple

## 5. Diffie–Hellman key exchange

Diffie–Hellman allows two parties to derive the same secret over a public connection.

### Public parameters

Start with:

- a large prime modulus `p`
- a generator `g`

The values `p` and `g` are public.

### Alice and Bob

Alice chooses a private exponent `a`.

Bob chooses a private exponent `b`.

```text
Alice computes: A = g^a mod p
Bob computes:   B = g^b mod p
```

They exchange `A` and `B` publicly:

```text
Alice sends A to Bob
Bob sends B to Alice
```

### Shared secret

Alice combines Bob's public value with her private exponent:

```text
s = B^a mod p
```

Bob combines Alice's public value with his private exponent:

```text
s = A^b mod p
```

Both calculations give the same result:

```text
B^a ≡ (g^b)^a ≡ g^(ba) mod p
A^b ≡ (g^a)^b ≡ g^(ab) mod p

Since ab = ba:

B^a ≡ A^b mod p
```

The shared secret is therefore:

```text
s = g^(ab) mod p
```

An observer sees `p`, `g`, `A`, and `B`, but does not know `a` or `b`.

## 6. Practice

1. What does `343 mod 55` equal?
2. Given `p = 5`, `q = 11`, and `e = 3`, what are `n`, `φ(n)`, and `d`?
3. Why must `gcd(e, φ(n)) = 1`?
4. In RSA, what operation produces the ciphertext?
5. In Diffie–Hellman, why do both parties calculate the same secret?

<details>
<summary>Answers</summary>

1. `13`.
2. `n = 55`, `φ(n) = 40`, and `d = 27`.
3. It guarantees that `e` has a multiplicative inverse modulo `φ(n)`, allowing the private exponent `d` to be found.
4. `c = m^e mod n`.
5. Alice calculates `(g^b)^a`, while Bob calculates `(g^a)^b`; both equal `g^(ab) mod p`.

</details>
