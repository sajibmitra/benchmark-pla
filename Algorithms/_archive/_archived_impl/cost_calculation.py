from rpla import RPLA
from literal import Literal

class CostCalculation:
    def __init__(self, rpla, quiet=False):
        self.functions = rpla.functions
        self.products = rpla.products
        self.finalProducts = []
        self.literals = []
        self.quantumCost = 0
        self.garbages = 0
        self.gates = 0
        self.delay = 0
        self.xorTDOT = 0
        self.quiet = quiet
        self.ancilla_input_count = 0
        # PTL / gate-mix accounting (Mitra2012: MUX AND-plane + Feynman XOR+AND planes)
        self.feynman_xor_plane_gates = 0
        self.mux_and_gates = 0
        self.feynman_and_plane_gates = 0
        self.umg_template_gates = 0
        self.ung_template_gates = 0
        self.and_template_gate_total = 0
        # Table 9 construction primitives (SW, CP, RX, OP, BU)
        self.n_literal_swaps = 0
        self.n_signal_copies = 0
        self.n_routing_cross = 0
        self.n_output_preserve = 0
        self.n_bennett_uncompute = 0
        self.n_and_dot = 0
        self.n_xor_dot = 0
        self.n_primed_templates = 0
        self.n_swap_literals = 0
        self.n_nabla = 0
        self.n_triangle = 0
        self.n_lambda = 0
        self.n_f2g_copies = 0

    def overlay_metrics(self) -> dict:
        """Literal swaps, signal copies, routing crossings, output preservations, Bennett uncompute."""
        return {
            "sw": int(self.n_literal_swaps),
            "cp": int(self.n_signal_copies),
            "rx": int(self.n_routing_cross),
            "op": int(self.n_output_preserve),
            "bu": int(self.n_bennett_uncompute),
        }

    def _finish_and_overlay(
        self,
        *,
        primed: int,
        swap_literals: int,
        ndot: int,
        n_inputs: int,
        g_and: int,
        extra_copies: int = 0,
    ) -> None:
        self.n_primed_templates = int(primed)
        self.n_swap_literals = int(swap_literals)
        self.n_literal_swaps = int(primed) + int(swap_literals)
        self.n_and_dot = int(ndot)
        self.n_f2g_copies = int(extra_copies)
        self.n_output_preserve = int(n_inputs)
        self.n_bennett_uncompute = int(max(0, g_and))

    def _finish_xor_overlay(
        self,
        *,
        nabla: int = 0,
        triangle: int = 0,
        lambda_xor: int = 0,
        xdot: int = 0,
        extra_copies: int = 0,
    ) -> None:
        self.n_nabla = int(nabla)
        self.n_triangle = int(triangle)
        self.n_lambda = int(lambda_xor)
        self.n_xor_dot = int(xdot)
        self.n_signal_copies = (
            int(nabla) + int(triangle) + int(extra_copies) + int(self.n_f2g_copies)
        )
        self.n_routing_cross = int(self.n_and_dot) + int(xdot)

    def xorPlane(self, plane_banner="Mitra2012 Design"):
        self.xorTDOT = 0
        totalXOROperation = 0
        self.sortFunctions()
        self.resetFlagOfProduct()
        for i in range(len(self.functions)):
            tempFunction = self.functions[i]
            totalXOROperation += tempFunction.getSize() - 1
            if tempFunction.getSize() == 1:
                if not self.products[tempFunction.productsList[0]].flag:
                    self.xorTDOT += 1
                    self.products[tempFunction.productsList[0]].flag = True
                    self.finalProducts.append(self.products[tempFunction.productsList[0]])
                    tempFunction.productsList[0] = len(self.finalProducts) - 1
            else:
                flag = 0
                for j in range(tempFunction.getSize()):
                    product_index = tempFunction.productsList[j]
                    if not self.products[product_index].flag:
                        if flag == 0:
                            flag = 1
                            self.xorTDOT += 1
                        self.products[product_index].flag = True
                        self.finalProducts.append(self.products[product_index])
                        tempFunction.productsList[j] = len(self.finalProducts) - 1
                    else:
                        tempFunction.productsList[j] = self.getUpdatedIdOfPro(tempFunction.productsList[j])
            self.functions[i] = tempFunction
        self.products = self.finalProducts
        self.sortProductListOfFunc()
        self.resetFlagOfProduct()
        for i in range(len(self.functions)):
            tempFunction = self.functions[i]
            count = 0
            if tempFunction.productsList:
                count = self.products[tempFunction.productsList[0]].delayCountXOR
            flag = 0
            for j in range(tempFunction.getSize()):
                prod_index = tempFunction.productsList[j]
                if not self.products[prod_index].flag:
                    flag = 1
                    self.products[prod_index].flag = True
                if self.products[prod_index].delayCountXOR + 1 > count:
                    count = self.products[prod_index].delayCountXOR + 1
                else:
                    count += 1
                if j == tempFunction.getSize() - 1 and flag == 1:
                    count -= 1
                self.products[prod_index].delayCountXOR = count

        total_gates = totalXOROperation + len(self.functions) - self.xorTDOT
        total_garbages = len(self.products) - self.xorTDOT
        total_quantum_cost = total_gates
        total_ancilla_input_count = len(self.functions) + total_garbages - len(self.products)
        self.quantumCost = total_quantum_cost
        self.gates = total_gates
        self.garbages = total_garbages
        self.ancilla_input_count = total_ancilla_input_count
        self.feynman_xor_plane_gates = int(total_gates)

        if not self.quiet:
            print("==========================================================")
            print(f"                {plane_banner}")
            print("==========================================================")
            print("                Sorted FUNCTIONS ")
            self.showFunctions()
            print("==========================================================")
            print("               Rearranged PRODUCTS ")
            self.showProducts()
            print("==========================================================")
            print("             Calculation of EX-OR Plane")
            print("==========================================================")
            print(f"Total EXOR Operations : {totalXOROperation}")
            print(f"TDOT                  : {self.xorTDOT}")
            print(f"Feynman Gate          : {total_gates}")
            print(f"Garbage, GB           : {total_garbages}")
            print(f"Ancilla, AI           : {total_ancilla_input_count}")
            print(f"Quantum Cost          : {total_quantum_cost}")
            print("==========================================================")

    def andPlane(self):
        andTDOT = 0
        totalANDOperation = 0
        totalGarbages = 0
        constantProductExist = False
        self.initializeLiteral()
        for i in range(len(self.products)):
            tempProduct = self.products[i]
            flag = False
            if tempProduct.getSize() > 0:
                for j in tempProduct.literals:
                    index = j
                    if not flag and not self.literals[index].flag and tempProduct.bitPattern[index] == '1':
                        andTDOT += 1
                        self.literals[index].dotFlag = True
                    flag = True
                    self.literals[index].flag = True
                totalANDOperation += tempProduct.getSize() - 1
            else:
                constantProductExist = True
        for i in range(len(self.literals)):
            tempLiteral = self.literals[i]
            tempLiteral.productsList.sort(reverse=True)
            count = 0
            if tempLiteral.productsList:
                count = self.products[tempLiteral.productsList[0]].delayCountAND
            for j in tempLiteral.productsList:
                if self.products[j].delayCountAND + 1 > count:
                    count = self.products[j].delayCountAND + 1
                else:
                    count += 1
                if j == tempLiteral.productsList[-1] and tempLiteral.dotFlag:
                    count -= 1
                self.products[j].delayCountAND = count
        if constantProductExist:
            totalXOROperation = len(self.products) - andTDOT - 1
        else:
            totalXOROperation = len(self.products) - andTDOT
        totalGarbages = totalANDOperation + len(self.literals) - andTDOT
        total_ancilla_input_count = len(self.products) + totalGarbages  - len(self.literals)
        total_quantum_cost =  totalANDOperation * 4 + totalXOROperation
        total_gates = totalANDOperation + totalXOROperation

        self.quantumCost += total_quantum_cost
        self.delay = 0
        for j in range(len(self.products)):
            self.delay = max(self.delay, self.products[j].delayCountAND + self.products[j].delayCountXOR)
        self.gates += total_gates
        self.garbages += totalGarbages
        self.ancilla_input_count += total_ancilla_input_count
        self.mux_and_gates = int(totalANDOperation)
        self.feynman_and_plane_gates = int(totalXOROperation)
        if not self.quiet:
            print("==========================================================")
            print("             Calculation of AND Plane")
            print("==========================================================")
            print(f"Total AND Operations: {totalANDOperation}")
            print(f"TDOT                : {andTDOT}")
            print(f"Total MUX Gates (MG): {totalANDOperation}")
            print(f"Total Feynman Gate  : {totalXOROperation}")
            print("==========================================================")
            print(f"Total Gates, GT     : {total_gates}")
            print(f"Garbage, GB         : {totalGarbages}")
            print(f"Ancilla, AI         : {total_ancilla_input_count}")
            print(f"Quantum Cost        : {total_quantum_cost}")
            print("==================        END       =====================")
           

    def initializeLiteral(self):
        self.literals = []
        for i in range(len(self.products)):
            tempProduct = self.products[i]
            item = tempProduct.bitPattern
            for j in range(len(item)):
                if i == 0:
                    self.literals.append(Literal(j))
                if item[j] in ['1', '0']:
                    self.literals[j].addProduct(i)

    def resetFlagOfProduct(self):
        for product in self.products:
            product.flag = False
            product.delayCountAND = 0
            product.delayCountXOR = 0

    def getUpdatedIdOfPro(self, product_index):
        """Map current products-list index to index in finalProducts via stable Product.id."""
        pid = self.products[product_index].id
        for i, prod in enumerate(self.finalProducts):
            if prod.id == pid:
                return i
        return 0

    def sortFunctions(self):
        self.functions.sort(key=lambda f: f.getSize())

    def sortProductListOfFunc(self):
        for i in range(len(self.functions)):
            self.functions[i].productsList.sort()

    def showProducts(self):
        print("----------------------------------------------------------")
        for product in self.products:
            line = f"Product [{product.id}]: {product.bitPattern}  --"
            line += ",".join(f"f{j}({pos})" for j, pos in enumerate(product.functions) if pos >= 0)
            print(line)
        print("----------------------------------------------------------")

    def showFunctions(self):
        print("----------------------------------------------------------")
        for function in self.functions:
            line = f"Function [{function.id}]: "
            line += ",".join(f"P{pos}" for pos in function.productsList)
            print(line)
        print("----------------------------------------------------------")