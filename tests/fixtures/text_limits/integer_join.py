# The repeated separator would need 160 MiB. str.join must first consume
# the generator, which raises on the last integer with the default digit limit.
separator = " " * (16 << 20)
values = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10**5000]
try:
    print(len(separator.join(str(value) for value in values)))
except ValueError:
    print("digit limit")
