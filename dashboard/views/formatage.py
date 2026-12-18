COURT = "Janv. Févr. Mars Avr. Mai Juin Juil. Août Sept. Oct. Nov. Déc.".split()


def fr(v, chiffres=0):
    return f"{v:,.{chiffres}f}".replace(",", " ").replace(".", ",")
